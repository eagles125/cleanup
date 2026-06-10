"""Recycle Bin discovery scanner."""

from __future__ import annotations

from collections.abc import Iterator

from cleanup_assistant.core.models import CleanupCategory, CleanupFinding, FindingKind, SafetyLevel
from cleanup_assistant.plugins.builtins.common import (
    category,
    enabled,
    env_path,
    file_finding,
    iter_files,
)
from cleanup_assistant.plugins.contract import ScanContext


class Plugin:
    """Discover recycle bin items without emptying the bin."""

    plugin_id = "builtin_recycle_bin"
    display_name = "Recycle Bin"
    version = "1.0.0"
    requires_elevation = False
    categories: tuple[CleanupCategory, ...] = (
        category(
            "recycle_bin",
            "Recycle Bin",
            "Files already moved to the Recycle Bin.",
        ),
    )

    def scan(self, context: ScanContext) -> Iterator[CleanupFinding]:
        if not enabled(context, "recycle_bin"):
            return
        roots = (
            env_path(context.environ, "RECYCLE_BIN"),
            env_path(context.environ, "SystemDrive", "$Recycle.Bin"),
        )
        for path in iter_files(roots, context):
            yield file_finding(
                plugin_id=self.plugin_id,
                category_id="recycle_bin",
                path=path,
                kind=FindingKind.RECYCLE_BIN_ITEM,
                safety=SafetyLevel.CAUTION,
                recommendation="Review before permanently removing recycle bin contents.",
                evidence=("Located in the configured Recycle Bin directory.",),
            )
