"""Crash dump scanner."""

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

_DUMP_SUFFIXES = frozenset({".dmp", ".mdmp", ".hdmp"})


class Plugin:
    """Discover Windows crash dump files."""

    plugin_id = "builtin_crash_dumps"
    display_name = "Crash dumps"
    version = "1.0.0"
    requires_elevation = False
    categories: tuple[CleanupCategory, ...] = (
        category(
            "crash_dumps",
            "Crash dumps",
            "Application and system crash dump files.",
        ),
    )

    def scan(self, context: ScanContext) -> Iterator[CleanupFinding]:
        if not enabled(context, "crash_dumps"):
            return
        roots = (
            env_path(context.environ, "LOCALAPPDATA", "CrashDumps"),
            env_path(context.environ, "SystemRoot", "Minidump"),
        )
        for path in iter_files(roots, context, include_file=_is_dump_file):
            yield file_finding(
                plugin_id=self.plugin_id,
                category_id="crash_dumps",
                path=path,
                safety=SafetyLevel.CAUTION,
                recommendation="Review diagnostic value before removing through the cleanup plan.",
                evidence=("Located in a known crash dump directory.",),
            )


def _is_dump_file(path: Path) -> bool:
    return path.suffix.casefold() in _DUMP_SUFFIXES
