"""Application cache scanner."""

from __future__ import annotations

from collections.abc import Iterator

from cleanup_assistant.core.models import CleanupCategory, CleanupFinding, SafetyLevel
from cleanup_assistant.plugins.builtins.common import (
    category,
    enabled,
    env_path,
    file_finding,
    iter_files,
    third_party_enabled,
)
from cleanup_assistant.plugins.contract import ScanContext


class Plugin:
    """Discover selected application cache directories."""

    plugin_id = "builtin_app_cache"
    display_name = "Application caches"
    version = "1.0.0"
    requires_elevation = False
    categories: tuple[CleanupCategory, ...] = (
        category(
            "app_cache",
            "Application cache",
            "Discardable cache files from common application data folders.",
        ),
    )

    def scan(self, context: ScanContext) -> Iterator[CleanupFinding]:
        if not enabled(context, "app_cache") or not third_party_enabled(context):
            return
        roots = (
            env_path(context.environ, "LOCALAPPDATA", "ExampleVendor", "ExampleApp", "Cache"),
            env_path(context.environ, "LOCALAPPDATA", "Discord", "Cache"),
            env_path(context.environ, "LOCALAPPDATA", "Slack", "Cache"),
            env_path(context.environ, "APPDATA", "Code", "Cache"),
        )
        for path in iter_files(roots, context):
            yield file_finding(
                plugin_id=self.plugin_id,
                category_id="app_cache",
                path=path,
                safety=SafetyLevel.SAFE,
                recommendation="Remove through the cleanup plan when the application is closed.",
                evidence=("Located under a known application cache directory.",),
            )
