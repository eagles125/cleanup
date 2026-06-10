"""Log file scanner."""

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

_LOG_SUFFIXES = frozenset({".log", ".old", ".trace"})


class Plugin:
    """Discover log files from known log directories."""

    plugin_id = "builtin_logs"
    display_name = "Logs"
    version = "1.0.0"
    requires_elevation = False
    categories: tuple[CleanupCategory, ...] = (
        category(
            "logs",
            "Log files",
            "Diagnostic logs that may be safe to remove after review.",
        ),
    )

    def scan(self, context: ScanContext) -> Iterator[CleanupFinding]:
        if not enabled(context, "logs"):
            return
        roots = (
            env_path(context.environ, "ProgramData", "CleanupAssistantTest", "Logs"),
            env_path(context.environ, "SystemRoot", "Logs"),
        )
        for path in iter_files(roots, context, include_file=_is_log_file):
            yield file_finding(
                plugin_id=self.plugin_id,
                category_id="logs",
                path=path,
                safety=SafetyLevel.CAUTION,
                recommendation="Review logs before removing them through the cleanup plan.",
                evidence=("Located in a known log directory with a log-like extension.",),
            )


def _is_log_file(path: Path) -> bool:
    return path.suffix.casefold() in _LOG_SUFFIXES
