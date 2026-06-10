"""Windows update leftovers scanner."""

from __future__ import annotations

from collections.abc import Iterator

from cleanup_assistant.core.models import CleanupCategory, CleanupFinding, SafetyLevel
from cleanup_assistant.plugins.builtins.common import (
    category,
    enabled,
    env_path,
    file_finding,
    iter_files,
)
from cleanup_assistant.plugins.contract import ScanContext


class Plugin:
    """Discover Windows Update download leftovers."""

    plugin_id = "builtin_update_leftovers"
    display_name = "Update leftovers"
    version = "1.0.0"
    requires_elevation = True
    categories: tuple[CleanupCategory, ...] = (
        category(
            "update_leftovers",
            "Update leftovers",
            "Downloaded Windows Update payloads left after servicing.",
            requires_elevation=True,
        ),
    )

    def scan(self, context: ScanContext) -> Iterator[CleanupFinding]:
        if not enabled(context, "update_leftovers"):
            return
        root = env_path(context.environ, "SystemRoot", "SoftwareDistribution", "Download")
        for path in iter_files((root,), context):
            yield file_finding(
                plugin_id=self.plugin_id,
                category_id="update_leftovers",
                path=path,
                safety=SafetyLevel.CAUTION,
                recommendation="Remove through the cleanup plan only when Windows Update is idle.",
                evidence=("Located in the Windows Update download cache.",),
                requires_elevation=True,
            )
