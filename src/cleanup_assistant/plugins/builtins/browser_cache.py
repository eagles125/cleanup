"""Common browser cache scanner."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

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
    """Discover common browser cache files without touching browser state."""

    plugin_id = "builtin_browser_cache"
    display_name = "Browser caches"
    version = "1.0.0"
    requires_elevation = False
    categories: tuple[CleanupCategory, ...] = (
        category(
            "browser_cache",
            "Browser cache",
            "Cache files from common Chromium and Firefox profiles.",
        ),
    )

    def scan(self, context: ScanContext) -> Iterator[CleanupFinding]:
        if not enabled(context, "browser_cache") or not third_party_enabled(context):
            return
        roots = (
            env_path(
                context.environ,
                "LOCALAPPDATA",
                "Google",
                "Chrome",
                "User Data",
                "Default",
                "Cache",
            ),
            env_path(
                context.environ,
                "LOCALAPPDATA",
                "Microsoft",
                "Edge",
                "User Data",
                "Default",
                "Cache",
            ),
            *self._firefox_cache_roots(context),
        )
        for path in iter_files(roots, context):
            yield file_finding(
                plugin_id=self.plugin_id,
                category_id="browser_cache",
                path=path,
                safety=SafetyLevel.SAFE,
                recommendation="Remove through the cleanup plan after closing the browser.",
                evidence=("Located under a known browser cache directory.",),
            )

    def _firefox_cache_roots(self, context: ScanContext) -> tuple[Path, ...]:
        profiles_root = env_path(context.environ, "LOCALAPPDATA", "Mozilla", "Firefox", "Profiles")
        if profiles_root is None or not profiles_root.exists():
            return ()
        roots: list[Path] = []
        for profile in profiles_root.iterdir():
            if not profile.is_dir():
                continue
            roots.append(profile / "cache2")
            roots.append(profile / "startupCache")
        return tuple(roots)
