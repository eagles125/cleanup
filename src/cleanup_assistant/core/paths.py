"""Windows-aware path helpers for application data and cleanup safety."""

from __future__ import annotations

import ntpath
import os
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath

from platformdirs import user_data_dir

APP_AUTHOR = "CleanupAssistant"
APP_NAME = "WindowsCleanupAssistant"


def app_data_dir(*, app_name: str = APP_NAME, app_author: str = APP_AUTHOR) -> Path:
    """Return the per-user application data directory."""

    return Path(user_data_dir(app_name, app_author))


def config_file_path() -> Path:
    """Return the default JSON strategy path."""

    return app_data_dir() / "strategy.json"


def log_file_path() -> Path:
    """Return the default JSON Lines run log path."""

    return app_data_dir() / "logs" / "runs.jsonl"


@dataclass(slots=True)
class SafePathHelper:
    """Normalize paths and apply protected-root checks."""

    protected_roots: frozenset[str]
    allowed_cleanup_roots: frozenset[str] = frozenset()

    @classmethod
    def default(cls) -> SafePathHelper:
        system_root = os.environ.get("SYSTEMROOT", r"C:\Windows")
        protected = frozenset(
            {
                system_root,
                os.environ.get("PROGRAMFILES", r"C:\Program Files"),
                os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"),
            }
        )
        windows_temp = _normalize_path(str(PureWindowsPath(system_root) / "Temp"))
        return cls(
            protected_roots=frozenset(_normalize_path(path) for path in protected),
            allowed_cleanup_roots=frozenset({windows_temp}),
        )

    def normalize(self, path: str | Path) -> str:
        return _normalize_path(str(path))

    def is_under(self, path: str | Path, root: str | Path) -> bool:
        normalized_path = self.normalize(path)
        normalized_root = self.normalize(root)
        return normalized_path == normalized_root or normalized_path.startswith(
            normalized_root + "\\"
        )

    def is_protected(self, path: str | Path) -> bool:
        normalized = self.normalize(path)
        return any(
            normalized == root or normalized.startswith(root + "\\")
            for root in self.protected_roots
        )

    def is_allowed_cleanup_path(self, path: str | Path, excluded_paths: frozenset[str]) -> bool:
        if not self.is_absolute_non_root(path):
            return False
        normalized = self.normalize(path)
        excluded = frozenset(self.normalize(excluded_path) for excluded_path in excluded_paths)
        if any(normalized == root or normalized.startswith(root + "\\") for root in excluded):
            return False
        return not self.is_protected(normalized) or any(
            normalized == root or normalized.startswith(root + "\\")
            for root in self.allowed_cleanup_roots
        )

    def is_absolute_non_root(self, path: str | Path) -> bool:
        raw_path = str(path).strip()
        if not raw_path:
            return False
        windows_path = PureWindowsPath(raw_path)
        if not windows_path.is_absolute():
            return False
        normalized = self.normalize(raw_path)
        anchor = _normalize_path(windows_path.anchor)
        return normalized != anchor


def _normalize_path(path: str) -> str:
    normalized = ntpath.normpath(str(PureWindowsPath(path)))
    return str(PureWindowsPath(normalized)).casefold().rstrip("\\/")
