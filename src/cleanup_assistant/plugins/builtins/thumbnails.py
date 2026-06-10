"""Windows thumbnail cache scanner."""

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
)
from cleanup_assistant.plugins.contract import ScanContext


class Plugin:
    """Discover Windows Explorer thumbnail cache databases."""

    plugin_id = "builtin_thumbnails"
    display_name = "Thumbnail cache"
    version = "1.0.0"
    requires_elevation = False
    categories: tuple[CleanupCategory, ...] = (
        category(
            "thumbnails",
            "Thumbnail cache",
            "Explorer thumbnail cache databases.",
        ),
    )

    def scan(self, context: ScanContext) -> Iterator[CleanupFinding]:
        if not enabled(context, "thumbnails"):
            return
        root = env_path(context.environ, "LOCALAPPDATA", "Microsoft", "Windows", "Explorer")
        for path in iter_files((root,), context, include_file=_is_thumbnail_cache):
            yield file_finding(
                plugin_id=self.plugin_id,
                category_id="thumbnails",
                path=path,
                safety=SafetyLevel.SAFE,
                recommendation=(
                    "Remove through the cleanup plan to let Explorer rebuild thumbnails."
                ),
                evidence=("Located in the Explorer thumbnail cache directory.",),
            )


def _is_thumbnail_cache(path: Path) -> bool:
    return path.name.casefold().startswith("thumbcache_") and path.suffix.casefold() == ".db"
