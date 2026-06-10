"""Sample extension plugin used by plugin author documentation tests."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from cleanup_assistant.core.models import CleanupCategory, CleanupFinding, FindingKind, SafetyLevel
from cleanup_assistant.plugins.contract import ScanContext


class Plugin:
    """Discover disposable files in a configured sample cache directory."""

    plugin_id = "sample_cache_plugin"
    display_name = "Sample cache plugin"
    version = "1.0.0"
    requires_elevation = False
    categories: tuple[CleanupCategory, ...] = (
        CleanupCategory(
            id="sample_cache",
            label="Sample cache",
            description="Disposable cache files from a documented extension fixture.",
            source="extension",
            requires_elevation=False,
            default_enabled=True,
        ),
    )

    def scan(self, context: ScanContext) -> Iterator[CleanupFinding]:
        cache_dir = context.environ.get("SAMPLE_CACHE_DIR")
        if not cache_dir:
            return
        root = Path(cache_dir)
        if not root.exists():
            return
        for path in root.iterdir():
            if context.cancellation_token.is_cancelled():
                return
            if not path.is_file():
                continue
            yield CleanupFinding(
                id=f"{self.plugin_id}:sample_cache:{path}",
                category_id="sample_cache",
                kind=FindingKind.FILE,
                display_name=path.name,
                location=str(path),
                estimated_size_bytes=path.stat().st_size,
                safety=SafetyLevel.SAFE,
                recommendation="Delete through the core cleanup workflow after review.",
                evidence=("Located by the documented sample extension plugin.",),
                selected_by_default=True,
                requires_elevation=False,
                last_modified=None,
            )
