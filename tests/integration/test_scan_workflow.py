from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from importlib import import_module
from time import perf_counter
from typing import Any, Protocol, cast

import pytest

from cleanup_assistant.core.models import (
    CleanupCategory,
    CleanupFinding,
    CleanupStrategy,
    FindingKind,
    SafetyLevel,
)
from cleanup_assistant.core.planner import PlanValidationError, create_cleanup_plan
from cleanup_assistant.plugins.contract import ScanContext
from cleanup_assistant.ui.workers import CancellationToken

pytestmark = pytest.mark.integration

NOW = datetime(2026, 6, 9, 12, 0, tzinfo=UTC)


class CancellableToken(Protocol):
    def cancel(self) -> None: ...

    def is_cancelled(self) -> bool: ...


def load_scan_orchestrator() -> type[Any]:
    try:
        module = import_module("cleanup_assistant.core.scanner")
    except ModuleNotFoundError:
        pytest.fail(
            "cleanup_assistant.core.scanner.ScanOrchestrator is not implemented for US2.",
        )
    orchestrator = getattr(module, "ScanOrchestrator", None)
    if orchestrator is None:
        pytest.fail("ScanOrchestrator is not implemented for US2 scan workflow.")
    return cast(type[Any], orchestrator)


def make_strategy(
    *,
    enabled_categories: frozenset[str],
    default_selected_categories: frozenset[str] | None = None,
    include_registry_scan: bool = True,
) -> CleanupStrategy:
    return CleanupStrategy(
        version=1,
        enabled_categories=enabled_categories,
        default_selected_categories=default_selected_categories or enabled_categories,
        maximum_default_safety=SafetyLevel.CAUTION,
        skip_recent_hours=24,
        preview_only=False,
        include_third_party=True,
        include_registry_scan=include_registry_scan,
        excluded_paths=frozenset(),
    )


def make_finding(
    finding_id: str,
    *,
    category_id: str = "user_temp",
    kind: FindingKind = FindingKind.FILE,
    safety: SafetyLevel = SafetyLevel.SAFE,
    selected_by_default: bool = False,
) -> CleanupFinding:
    return CleanupFinding(
        id=finding_id,
        category_id=category_id,
        kind=kind,
        display_name=finding_id,
        location=(
            r"HKCU\Software\StaleApp"
            if kind is FindingKind.REGISTRY_KEY
            else rf"C:\Users\Ada\AppData\Local\Temp\{finding_id}.tmp"
        ),
        estimated_size_bytes=None if kind is FindingKind.REGISTRY_KEY else 128,
        safety=safety,
        recommendation="Review the finding before cleanup.",
        evidence=("US2 scan workflow fixture.",),
        selected_by_default=selected_by_default,
        requires_elevation=False,
        last_modified=NOW - timedelta(hours=48),
    )


@dataclass(slots=True)
class RecordingPlugin:
    category_id: str
    findings: tuple[CleanupFinding, ...]
    plugin_id: str
    display_name: str
    version: str = "1.0.0"
    requires_elevation: bool = False
    scan_calls: int = 0
    yielded_count: int = 0
    categories: tuple[CleanupCategory, ...] = field(init=False)

    def __post_init__(self) -> None:
        self.categories = (
            CleanupCategory(
                id=self.category_id,
                label=self.display_name,
                description=f"{self.display_name} test category.",
                source="test",
                requires_elevation=False,
                default_enabled=True,
            ),
        )

    def scan(self, context: ScanContext) -> Iterator[CleanupFinding]:
        self.scan_calls += 1
        for finding in self.findings:
            if context.cancellation_token.is_cancelled():
                return
            self.yielded_count += 1
            yield finding


@dataclass(slots=True)
class CancellingPlugin(RecordingPlugin):
    cancel_before_finding_id: str = ""

    def scan(self, context: ScanContext) -> Iterator[CleanupFinding]:
        self.scan_calls += 1
        for finding in self.findings:
            if finding.id == self.cancel_before_finding_id:
                cast(CancellableToken, context.cancellation_token).cancel()
            if (
                context.cancellation_token.is_cancelled()
                and finding.id != self.cancel_before_finding_id
            ):
                return
            self.yielded_count += 1
            yield finding


def scan_batches(
    *,
    plugins: tuple[RecordingPlugin, ...],
    strategy: CleanupStrategy,
    cancellation_token: CancellationToken,
    batch_size: int = 2,
) -> Iterator[tuple[CleanupFinding, ...]]:
    orchestrator_class = load_scan_orchestrator()
    orchestrator = orchestrator_class(
        plugins=plugins,
        batch_size=batch_size,
        clock=lambda: NOW,
        environ={"TEMP": r"C:\Users\Ada\AppData\Local\Temp"},
        safe_paths=None,
    )
    stream = orchestrator.scan(
        strategy=strategy,
        cancellation_token=cancellation_token,
    )
    return cast(Iterator[tuple[CleanupFinding, ...]], iter(stream))


def flatten(batches: Iterator[tuple[CleanupFinding, ...]]) -> tuple[CleanupFinding, ...]:
    return tuple(finding for batch in batches for finding in batch)


def test_scan_orchestrator_filters_plugins_by_enabled_categories() -> None:
    enabled_plugin = RecordingPlugin(
        category_id="user_temp",
        plugin_id="user_temp_fixture",
        display_name="User temp fixture",
        findings=(make_finding("enabled"),),
    )
    disabled_plugin = RecordingPlugin(
        category_id="logs",
        plugin_id="logs_fixture",
        display_name="Logs fixture",
        findings=(make_finding("disabled", category_id="logs"),),
    )

    findings = flatten(
        scan_batches(
            plugins=(enabled_plugin, disabled_plugin),
            strategy=make_strategy(enabled_categories=frozenset({"user_temp"})),
            cancellation_token=CancellationToken(),
        ),
    )

    assert [finding.id for finding in findings] == ["enabled"]
    assert enabled_plugin.scan_calls == 1
    assert disabled_plugin.scan_calls == 0


def test_scan_orchestrator_yields_first_batch_before_full_enumeration() -> None:
    plugin = RecordingPlugin(
        category_id="user_temp",
        plugin_id="streaming_fixture",
        display_name="Streaming fixture",
        findings=tuple(make_finding(f"item-{index}") for index in range(5)),
    )
    stream = scan_batches(
        plugins=(plugin,),
        strategy=make_strategy(enabled_categories=frozenset({"user_temp"})),
        cancellation_token=CancellationToken(),
        batch_size=2,
    )

    first_batch = next(stream)

    assert [finding.id for finding in first_batch] == ["item-0", "item-1"]
    assert plugin.yielded_count < len(plugin.findings)
    assert [finding.id for finding in flatten(stream)] == ["item-2", "item-3", "item-4"]


def test_scan_orchestrator_cancel_token_stops_later_batches() -> None:
    token = CancellationToken()
    plugin = RecordingPlugin(
        category_id="user_temp",
        plugin_id="cancellable_fixture",
        display_name="Cancellable fixture",
        findings=tuple(make_finding(f"item-{index}") for index in range(1_000)),
    )
    stream = scan_batches(
        plugins=(plugin,),
        strategy=make_strategy(enabled_categories=frozenset({"user_temp"})),
        cancellation_token=token,
        batch_size=2,
    )

    first_batch = next(stream)
    token.cancel()
    started_at = perf_counter()
    tuple(stream)
    elapsed_seconds = perf_counter() - started_at

    assert [finding.id for finding in first_batch] == ["item-0", "item-1"]
    assert plugin.yielded_count < len(plugin.findings)
    assert elapsed_seconds < 2.0


def test_scan_orchestrator_flushes_partial_batch_after_cancellation() -> None:
    token = CancellationToken()
    plugin = CancellingPlugin(
        category_id="user_temp",
        plugin_id="partial_batch_fixture",
        display_name="Partial batch fixture",
        findings=tuple(make_finding(f"item-{index}") for index in range(3)),
        cancel_before_finding_id="item-2",
    )
    stream = scan_batches(
        plugins=(plugin,),
        strategy=make_strategy(enabled_categories=frozenset({"user_temp"})),
        cancellation_token=token,
        batch_size=2,
    )

    first_batch = next(stream)
    remaining = tuple(stream)

    assert [finding.id for finding in first_batch] == ["item-0", "item-1"]
    assert [[finding.id for finding in batch] for batch in remaining] == [["item-2"]]


def test_scan_orchestrator_preserves_registry_findings_as_read_only_not_cleanable() -> None:
    registry_plugin = RecordingPlugin(
        category_id="registry",
        plugin_id="registry_fixture",
        display_name="Registry fixture",
        findings=(
            make_finding(
                "registry-key",
                category_id="registry",
                kind=FindingKind.REGISTRY_KEY,
                safety=SafetyLevel.READ_ONLY,
                selected_by_default=True,
            ),
        ),
    )
    findings = flatten(
        scan_batches(
            plugins=(registry_plugin,),
            strategy=make_strategy(
                enabled_categories=frozenset({"registry"}),
                default_selected_categories=frozenset({"registry"}),
            ),
            cancellation_token=CancellationToken(),
        ),
    )

    assert len(findings) == 1
    assert findings[0].safety is SafetyLevel.READ_ONLY
    assert findings[0].selected_by_default is False
    with pytest.raises(PlanValidationError, match="registry|read-only"):
        create_cleanup_plan(
            findings,
            strategy=make_strategy(enabled_categories=frozenset({"registry"})),
            confirmed=True,
            now=NOW,
        )
