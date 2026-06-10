"""Streaming scan orchestration for cleanup discovery plugins."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from cleanup_assistant.core.models import CleanupFinding, CleanupStrategy
from cleanup_assistant.core.policy import filter_scan_findings
from cleanup_assistant.plugins.contract import (
    CleanupPlugin,
    ScanContext,
    scan_validated_plugin,
    validate_plugin_contract,
)

_REGISTRY_CATEGORY = "registry"


@dataclass(slots=True)
class ScanOrchestrator:
    """Coordinate read-only plugin scans and stream policy-filtered batches."""

    plugins: Iterable[CleanupPlugin]
    batch_size: int = 100
    clock: Callable[[], datetime] | None = None
    environ: Mapping[str, str] | None = None
    safe_paths: Any = None
    diagnostics: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.batch_size <= 0:
            msg = "batch_size must be > 0"
            raise ValueError(msg)
        self.plugins = tuple(self.plugins)
        if self.clock is None:
            self.clock = datetime.now
        if self.environ is None:
            self.environ = {}

    def scan(
        self,
        *,
        strategy: CleanupStrategy,
        cancellation_token: Any,
    ) -> Iterator[tuple[CleanupFinding, ...]]:
        """Yield validated cleanup findings in bounded batches."""

        buffer: list[CleanupFinding] = []
        context = self._make_context(strategy, cancellation_token)

        for plugin in self.plugins:
            if cancellation_token.is_cancelled():
                break

            try:
                if not self._plugin_has_enabled_category(plugin, strategy):
                    continue
                validate_plugin_contract(plugin)
                findings = scan_validated_plugin(plugin, context)
                for finding in findings:
                    filtered = filter_scan_findings((finding,), strategy, now=self._now())
                    for accepted in filtered:
                        buffer.append(accepted)
                        if len(buffer) >= self.batch_size:
                            yield self._flush(buffer)
                    if cancellation_token.is_cancelled():
                        break
            except Exception as exc:
                self._log_plugin_error(plugin, exc)
                continue

        if buffer:
            yield self._flush(buffer)

    def _make_context(self, strategy: CleanupStrategy, cancellation_token: Any) -> ScanContext:
        return ScanContext(
            strategy_snapshot=_strategy_snapshot(strategy),
            cancellation_token=cancellation_token,
            safe_paths=self.safe_paths,
            log_diagnostic=self.diagnostics.append,
            clock=self._now,
            environ=self.environ or {},
        )

    def _now(self) -> datetime:
        clock = self.clock
        if clock is None:
            return datetime.now()
        return clock()

    def _plugin_has_enabled_category(
        self,
        plugin: CleanupPlugin,
        strategy: CleanupStrategy,
    ) -> bool:
        category_ids = {category.id for category in plugin.categories}
        if not category_ids.intersection(strategy.enabled_categories):
            return False
        return strategy.include_registry_scan or category_ids != {_REGISTRY_CATEGORY}

    def _log_plugin_error(self, plugin: CleanupPlugin, exc: Exception) -> None:
        plugin_id = getattr(plugin, "plugin_id", type(plugin).__name__)
        self.diagnostics.append(f"{plugin_id}: {type(exc).__name__}: {exc}")

    @staticmethod
    def _flush(buffer: list[CleanupFinding]) -> tuple[CleanupFinding, ...]:
        batch = tuple(buffer)
        buffer.clear()
        return batch


def _strategy_snapshot(strategy: CleanupStrategy) -> dict[str, object]:
    return {
        "version": strategy.version,
        "enabled_categories": tuple(sorted(strategy.enabled_categories)),
        "default_selected_categories": tuple(sorted(strategy.default_selected_categories)),
        "maximum_default_safety": strategy.maximum_default_safety.value,
        "skip_recent_hours": strategy.skip_recent_hours,
        "preview_only": strategy.preview_only,
        "include_third_party": strategy.include_third_party,
        "include_registry_scan": strategy.include_registry_scan,
        "excluded_paths": tuple(sorted(strategy.excluded_paths)),
    }
