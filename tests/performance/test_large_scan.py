from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from importlib import import_module
from pathlib import Path
from time import perf_counter
from typing import Any, cast

import pytest

from cleanup_assistant.core.models import (
    CleanupCategory,
    CleanupFinding,
    CleanupStrategy,
    FindingKind,
    SafetyLevel,
)
from cleanup_assistant.plugins.contract import ScanContext
from cleanup_assistant.ui.workers import CancellationToken

pytestmark = pytest.mark.performance

NOW = datetime(2026, 6, 9, 12, 0, tzinfo=UTC)
LARGE_SCAN_TARGET_SIZE = 100_000
LARGE_SCAN_FIXTURE_SIZE = 5_000
BATCH_SIZE = 128


def load_scan_orchestrator() -> type[Any]:
    try:
        module = import_module("cleanup_assistant.core.scanner")
    except ModuleNotFoundError:
        pytest.fail(
            "cleanup_assistant.core.scanner.ScanOrchestrator is not implemented for US2.",
        )
    orchestrator = getattr(module, "ScanOrchestrator", None)
    if orchestrator is None:
        pytest.fail("ScanOrchestrator is not implemented for large scan performance tests.")
    return cast(type[Any], orchestrator)


def make_strategy() -> CleanupStrategy:
    return CleanupStrategy(
        version=1,
        enabled_categories=frozenset({"user_temp"}),
        default_selected_categories=frozenset({"user_temp"}),
        maximum_default_safety=SafetyLevel.CAUTION,
        skip_recent_hours=24,
        preview_only=False,
        include_third_party=True,
        include_registry_scan=True,
        excluded_paths=frozenset(),
    )


def make_finding(index: int, path: Path) -> CleanupFinding:
    return CleanupFinding(
        id=f"large-{index}",
        category_id="user_temp",
        kind=FindingKind.FILE,
        display_name=f"large-{index}",
        location=str(path),
        estimated_size_bytes=64,
        safety=SafetyLevel.SAFE,
        recommendation="Delete only after confirmation.",
        evidence=("Generated large scan fixture.",),
        selected_by_default=False,
        requires_elevation=False,
        last_modified=NOW - timedelta(hours=48),
    )


def create_disposable_files(root: Path, *, count: int = LARGE_SCAN_FIXTURE_SIZE) -> None:
    root.mkdir(parents=True, exist_ok=True)
    for index in range(count):
        (root / f"large-{index}.tmp").touch()


@dataclass(slots=True)
class LargeFilePlugin:
    root: Path
    plugin_id: str = "large_scan_fixture"
    display_name: str = "Large scan fixture"
    version: str = "1.0.0"
    requires_elevation: bool = False
    yielded_count: int = 0
    categories: tuple[CleanupCategory, ...] = field(init=False)

    def __post_init__(self) -> None:
        self.categories = (
            CleanupCategory(
                id="user_temp",
                label="User temp fixture",
                description="Synthetic large scan category.",
                source="test",
                requires_elevation=False,
                default_enabled=True,
            ),
        )

    def scan(self, context: ScanContext) -> Iterator[CleanupFinding]:
        for index, path in enumerate(sorted(self.root.iterdir())):
            if context.cancellation_token.is_cancelled():
                return
            self.yielded_count += 1
            yield make_finding(index, path)


def scan_batches(
    plugin: LargeFilePlugin,
    token: CancellationToken,
) -> Iterator[tuple[CleanupFinding, ...]]:
    orchestrator = load_scan_orchestrator()(
        plugins=(plugin,),
        batch_size=BATCH_SIZE,
        clock=lambda: NOW,
        environ={"TEMP": r"C:\Users\Ada\AppData\Local\Temp"},
        safe_paths=None,
    )
    stream = orchestrator.scan(strategy=make_strategy(), cancellation_token=token)
    return cast(Iterator[tuple[CleanupFinding, ...]], iter(stream))


def test_large_scan_emits_first_batch_before_complete_enumeration(
    benchmark: Any,
    tmp_path: Path,
) -> None:
    create_disposable_files(tmp_path)

    def emit_first_batch() -> tuple[tuple[CleanupFinding, ...], int]:
        plugin = LargeFilePlugin(tmp_path)
        stream = scan_batches(plugin, CancellationToken())
        first_batch = next(stream)
        return first_batch, plugin.yielded_count

    first_batch, yielded_count = benchmark(emit_first_batch)

    assert len(first_batch) == BATCH_SIZE
    assert yielded_count <= LARGE_SCAN_TARGET_SIZE
    assert yielded_count < LARGE_SCAN_FIXTURE_SIZE


def test_large_scan_cancel_request_finishes_within_two_seconds(tmp_path: Path) -> None:
    create_disposable_files(tmp_path)
    token = CancellationToken()
    plugin = LargeFilePlugin(tmp_path)
    stream = scan_batches(plugin, token)

    first_batch = next(stream)
    token.cancel()
    started_at = perf_counter()
    remaining = tuple(stream)
    elapsed_seconds = perf_counter() - started_at

    assert len(first_batch) == BATCH_SIZE
    assert plugin.yielded_count < LARGE_SCAN_FIXTURE_SIZE
    assert sum(len(batch) for batch in remaining) < LARGE_SCAN_FIXTURE_SIZE
    assert elapsed_seconds < 2.0
