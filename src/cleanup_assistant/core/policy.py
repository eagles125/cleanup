"""Policy filtering and conservative default selection."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import PureWindowsPath

from cleanup_assistant.core.models import CleanupFinding, CleanupStrategy, FindingKind
from cleanup_assistant.core.safety import can_default_select

_REGISTRY_CATEGORY = "registry"


def filter_scan_findings(
    findings: Iterable[CleanupFinding],
    strategy: CleanupStrategy,
    *,
    now: datetime,
) -> tuple[CleanupFinding, ...]:
    """Apply category/path filters and compute selected_by_default."""

    filtered: list[CleanupFinding] = []
    excluded_paths = tuple(_normalize_path(path) for path in strategy.excluded_paths)

    for finding in findings:
        if finding.category_id not in strategy.enabled_categories:
            continue
        if _is_registry_finding(finding) and not strategy.include_registry_scan:
            continue
        if _is_excluded_location(finding.location, excluded_paths):
            continue

        filtered.append(
            replace(
                finding,
                selected_by_default=_should_select_by_default(finding, strategy, now),
            )
        )

    return tuple(filtered)


def _should_select_by_default(
    finding: CleanupFinding,
    strategy: CleanupStrategy,
    now: datetime,
) -> bool:
    if finding.category_id not in strategy.default_selected_categories:
        return False
    if _is_registry_finding(finding):
        return False
    if not can_default_select(finding.safety, strategy.maximum_default_safety):
        return False
    if finding.last_modified is None:
        return False

    minimum_age = timedelta(hours=strategy.skip_recent_hours)
    return now - finding.last_modified >= minimum_age


def _is_registry_finding(finding: CleanupFinding) -> bool:
    return finding.kind is FindingKind.REGISTRY_KEY or finding.category_id == _REGISTRY_CATEGORY


def _normalize_path(path: str) -> str:
    return str(PureWindowsPath(path)).casefold().rstrip("\\/")


def _is_excluded_location(location: str, excluded_paths: tuple[str, ...]) -> bool:
    if not excluded_paths:
        return False
    normalized = _normalize_path(location)
    for excluded in excluded_paths:
        if normalized == excluded or normalized.startswith(excluded + "\\"):
            return True
    return False
