"""Read-only registry scanner plugin."""

from __future__ import annotations

from collections.abc import Iterator

from cleanup_assistant.core.models import CleanupCategory, CleanupFinding, FindingKind, SafetyLevel
from cleanup_assistant.plugins.builtins.common import category, enabled
from cleanup_assistant.plugins.contract import ScanContext


class Plugin:
    """Register the read-only registry category.

    Real registry discovery is intentionally conservative in the first version and may yield no
    findings. Any future findings from this plugin must remain REGISTRY_KEY + READ_ONLY.
    """

    plugin_id = "builtin_registry"
    display_name = "Registry read-only scan"
    version = "1.0.0"
    requires_elevation = False
    categories: tuple[CleanupCategory, ...] = (
        category(
            "registry",
            "Registry scan",
            "Suspected stale registry keys shown for review only.",
            default_enabled=True,
        ),
    )

    def scan(self, context: ScanContext) -> Iterator[CleanupFinding]:
        if not enabled(context, "registry"):
            return
        if not context.strategy_snapshot.get("include_registry_scan", True):
            return
        for key in self._configured_stale_keys(context):
            yield CleanupFinding(
                id=f"{self.plugin_id}:registry:{key}",
                category_id="registry",
                kind=FindingKind.REGISTRY_KEY,
                display_name=key,
                location=key,
                estimated_size_bytes=None,
                safety=SafetyLevel.READ_ONLY,
                recommendation="Review only. Registry cleanup is disabled in this version.",
                evidence=("Configured read-only registry discovery source.",),
                selected_by_default=False,
                requires_elevation=key.upper().startswith("HKLM"),
                last_modified=None,
            )

    def _configured_stale_keys(self, context: ScanContext) -> tuple[str, ...]:
        configured = context.environ.get("REGISTRY_STALE_KEYS", "")
        return tuple(key.strip() for key in configured.split(";") if key.strip())
