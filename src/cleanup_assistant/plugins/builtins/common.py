"""Shared helpers for built-in read-only scanner plugins."""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable, Iterator, Mapping
from datetime import datetime
from pathlib import Path

from cleanup_assistant.core.models import CleanupCategory, CleanupFinding, FindingKind, SafetyLevel
from cleanup_assistant.plugins.contract import ScanContext

BUILT_IN_SOURCE = "built_in"


def category(
    category_id: str,
    label: str,
    description: str,
    *,
    requires_elevation: bool = False,
    default_enabled: bool = True,
) -> CleanupCategory:
    """Create a built-in cleanup category."""

    return CleanupCategory(
        id=category_id,
        label=label,
        description=description,
        source=BUILT_IN_SOURCE,
        requires_elevation=requires_elevation,
        default_enabled=default_enabled,
    )


def enabled(context: ScanContext, category_id: str) -> bool:
    """Return whether a category is enabled in the strategy snapshot."""

    configured = context.strategy_snapshot.get("enabled_categories")
    if configured is None:
        return True
    if isinstance(configured, str):
        return configured == category_id
    return category_id in configured


def third_party_enabled(context: ScanContext) -> bool:
    """Return whether third-party cache scanning is enabled."""

    return bool(context.strategy_snapshot.get("include_third_party", True))


def env_path(environ: Mapping[str, str], key: str, *children: str) -> Path | None:
    """Resolve an environment-backed path without falling back to the host."""

    value = environ.get(key)
    if not value:
        return None
    return Path(value).joinpath(*children)


def existing_roots(roots: Iterable[Path | None]) -> Iterator[Path]:
    """Yield existing roots lazily while preserving order."""

    seen: set[str] = set()
    for root in roots:
        if root is None:
            continue
        root_key = os.fspath(root).casefold()
        if root_key in seen or not root.exists():
            continue
        seen.add(root_key)
        yield root


def iter_files(
    roots: Iterable[Path | None],
    context: ScanContext,
    *,
    include_file: Callable[[Path], bool] | None = None,
) -> Iterator[Path]:
    """Yield files under roots without following symlinks or collecting all entries."""

    for root in existing_roots(roots):
        yield from _walk_files(root, context, predicate=include_file)


def _walk_files(
    root: Path,
    context: ScanContext,
    *,
    predicate: Callable[[Path], bool] | None,
) -> Iterator[Path]:
    stack = [root]
    while stack:
        if context.cancellation_token.is_cancelled():
            return
        current = stack.pop()
        try:
            with os.scandir(current) as entries:
                for entry in entries:
                    if context.cancellation_token.is_cancelled():
                        return
                    try:
                        if entry.is_symlink():
                            continue
                        path = Path(entry.path)
                        if hasattr(path, "is_junction") and path.is_junction():
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(path)
                            continue
                        if not entry.is_file(follow_symlinks=False):
                            continue
                    except OSError as exc:
                        context.log_diagnostic(f"Skipped inaccessible entry {entry.path}: {exc}")
                        continue

                    if predicate is not None and not predicate(path):
                        continue
                    yield path
        except OSError as exc:
            context.log_diagnostic(f"Skipped inaccessible directory {current}: {exc}")


def file_finding(
    *,
    plugin_id: str,
    category_id: str,
    path: Path,
    kind: FindingKind = FindingKind.FILE,
    safety: SafetyLevel = SafetyLevel.SAFE,
    recommendation: str,
    evidence: tuple[str, ...],
    requires_elevation: bool = False,
    selected_by_default: bool | None = None,
) -> CleanupFinding:
    """Build a cleanup finding for a filesystem path."""

    size, last_modified = _stat_path(path)
    location = str(path)
    return CleanupFinding(
        id=f"{plugin_id}:{category_id}:{location}",
        category_id=category_id,
        kind=kind,
        display_name=path.name or location,
        location=location,
        estimated_size_bytes=size,
        safety=safety,
        recommendation=recommendation,
        evidence=evidence,
        selected_by_default=(
            safety in (SafetyLevel.SAFE, SafetyLevel.CAUTION)
            if selected_by_default is None
            else selected_by_default
        ),
        requires_elevation=requires_elevation,
        last_modified=last_modified,
    )


def _stat_path(path: Path) -> tuple[int | None, datetime | None]:
    try:
        stat_result = path.stat()
    except OSError:
        return None, None
    return stat_result.st_size, datetime.fromtimestamp(stat_result.st_mtime).astimezone()
