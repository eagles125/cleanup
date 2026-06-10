"""Windows and user temporary file scanner."""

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
    """Discover Windows and user temporary files without modifying them."""

    plugin_id = "builtin_temp_files"
    display_name = "Temporary files"
    version = "1.0.0"
    requires_elevation = False
    categories: tuple[CleanupCategory, ...] = (
        category(
            "windows_temp",
            "Windows temporary files",
            "Files from the Windows temporary directory.",
            requires_elevation=True,
        ),
        category(
            "user_temp",
            "User temporary files",
            "Files from the current user's temporary directories.",
        ),
    )

    def scan(self, context: ScanContext) -> Iterator[CleanupFinding]:
        if enabled(context, "windows_temp"):
            yield from self._scan_windows_temp(context)
        if enabled(context, "user_temp"):
            yield from self._scan_user_temp(context)

    def _scan_windows_temp(self, context: ScanContext) -> Iterator[CleanupFinding]:
        root = env_path(context.environ, "SystemRoot", "Temp")
        for path in iter_files((root,), context):
            yield file_finding(
                plugin_id=self.plugin_id,
                category_id="windows_temp",
                path=path,
                safety=SafetyLevel.CAUTION,
                recommendation=(
                    "Review and remove through the cleanup plan if no installer is active."
                ),
                evidence=("Located under the Windows temporary directory.",),
                requires_elevation=True,
            )

    def _scan_user_temp(self, context: ScanContext) -> Iterator[CleanupFinding]:
        roots = (
            env_path(context.environ, "TEMP"),
            env_path(context.environ, "TMP"),
        )
        for path in iter_files(roots, context):
            yield file_finding(
                plugin_id=self.plugin_id,
                category_id="user_temp",
                path=path,
                safety=SafetyLevel.SAFE,
                recommendation="Remove through the cleanup plan when the owning app is closed.",
                evidence=("Located under the user temporary directory.",),
            )
