"""Plugin contract for read-only cleanup discovery."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol, cast, runtime_checkable

from cleanup_assistant.core.models import CleanupCategory, CleanupFinding, FindingKind, SafetyLevel


class PluginContractError(ValueError):
    """Raised when a plugin exposes unsafe or incomplete behavior."""


class CancellationToken(Protocol):
    """Small protocol shared by scanners and workers."""

    def is_cancelled(self) -> bool:
        """Return true when the caller requested cancellation."""


@dataclass(slots=True)
class ScanContext:
    """Context passed to plugin scans."""

    strategy_snapshot: Mapping[str, Any]
    cancellation_token: CancellationToken
    safe_paths: Any
    log_diagnostic: Callable[[str], None]
    clock: Callable[[], datetime]
    environ: Mapping[str, str]


@runtime_checkable
class CleanupPlugin(Protocol):
    """Read-only scanner plugin protocol."""

    plugin_id: str
    display_name: str
    version: str
    categories: tuple[CleanupCategory, ...]
    requires_elevation: bool

    def scan(self, context: ScanContext) -> Iterable[CleanupFinding]:
        """Yield cleanup findings without mutating system state."""


_DESTRUCTIVE_NAMES = frozenset({"delete", "cleanup", "purge", "remove", "execute"})


def validate_plugin_contract(plugin: object) -> None:
    """Validate metadata and reject destructive plugin capabilities."""

    for name in _DESTRUCTIVE_NAMES:
        if hasattr(plugin, name):
            msg = f"Plugin contract forbids destructive capability: {name}"
            raise PluginContractError(msg)

    for name in ("plugin_id", "display_name", "version", "categories", "requires_elevation"):
        value = getattr(plugin, name, None)
        if value in (None, ""):
            msg = f"Plugin is missing required metadata: {name}"
            raise PluginContractError(msg)

    plugin_any = cast(Any, plugin)
    plugin_id = plugin_any.plugin_id
    if not isinstance(plugin_id, str) or plugin_id.lower() != plugin_id:
        msg = "plugin_id must be a lowercase string"
        raise PluginContractError(msg)

    categories = plugin_any.categories
    if not isinstance(categories, tuple) or not categories:
        msg = "categories must be a non-empty tuple"
        raise PluginContractError(msg)
    if not all(isinstance(category, CleanupCategory) for category in categories):
        msg = "categories must contain CleanupCategory objects"
        raise PluginContractError(msg)

    scan = getattr(plugin, "scan", None)
    if not callable(scan):
        msg = "Plugin must expose scan(context)"
        raise PluginContractError(msg)


def scan_validated_plugin(
    plugin: CleanupPlugin,
    context: ScanContext,
) -> Iterable[CleanupFinding]:
    """Yield plugin findings only after centralized output validation."""

    for finding in plugin.scan(context):
        validate_finding_from_plugin(plugin, finding)
        yield finding


def validate_finding_from_plugin(plugin: CleanupPlugin, finding: CleanupFinding) -> None:
    """Validate a single plugin finding against category and registry safety rules."""

    if not isinstance(finding, CleanupFinding):
        msg = "Plugin scan must yield CleanupFinding objects"
        raise PluginContractError(msg)

    category_ids = {category.id for category in plugin.categories}
    if finding.category_id not in category_ids:
        msg = f"Plugin yielded finding for undeclared category: {finding.category_id}"
        raise PluginContractError(msg)

    if finding.category_id == "registry" or finding.kind is FindingKind.REGISTRY_KEY:
        if finding.kind is not FindingKind.REGISTRY_KEY:
            msg = "registry category findings must use REGISTRY_KEY kind"
            raise PluginContractError(msg)
        if finding.safety is not SafetyLevel.READ_ONLY:
            msg = "REGISTRY_KEY findings must use READ_ONLY safety"
            raise PluginContractError(msg)
