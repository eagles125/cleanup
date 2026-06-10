"""Installer cache scanner."""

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
    """Discover package installer cache files."""

    plugin_id = "builtin_installer_cache"
    display_name = "Installer cache"
    version = "1.0.0"
    requires_elevation = False
    categories: tuple[CleanupCategory, ...] = (
        category(
            "installer_cache",
            "Installer cache",
            "Package cache files that may be removable after review.",
        ),
    )

    def scan(self, context: ScanContext) -> Iterator[CleanupFinding]:
        if not enabled(context, "installer_cache"):
            return
        roots = (
            env_path(context.environ, "ProgramData", "Package Cache"),
            env_path(context.environ, "ProgramData", "PackageCache"),
        )
        for path in iter_files(roots, context):
            yield file_finding(
                plugin_id=self.plugin_id,
                category_id="installer_cache",
                path=path,
                safety=SafetyLevel.CAUTION,
                recommendation=(
                    "Review installer repair needs before removing through the cleanup plan."
                ),
                evidence=("Located in a known package cache directory.",),
            )
