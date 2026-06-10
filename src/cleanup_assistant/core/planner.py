"""Cleanup plan creation and validation."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from uuid import uuid4

from cleanup_assistant.core.models import (
    CleanupFinding,
    CleanupPlan,
    CleanupStrategy,
    FindingKind,
    SafetyLevel,
)
from cleanup_assistant.core.paths import SafePathHelper


class PlanValidationError(ValueError):
    """Raised when a cleanup plan would violate safety policy."""


def create_cleanup_plan(
    findings: Iterable[CleanupFinding],
    *,
    strategy: CleanupStrategy,
    confirmed: bool,
    now: datetime,
) -> CleanupPlan:
    """Create a cleanup plan from user-confirmed file or directory findings."""

    if not confirmed:
        msg = "cleanup plan requires explicit confirmation"
        raise PlanValidationError(msg)
    if strategy.preview_only:
        msg = "preview-only strategy cannot create a cleanup plan"
        raise PlanValidationError(msg)

    items = tuple(findings)
    safe_paths = SafePathHelper.default()
    for finding in items:
        _validate_plan_item(finding, strategy=strategy, safe_paths=safe_paths)

    return CleanupPlan(
        id=f"plan-{uuid4()}",
        created_at=now,
        strategy_summary=_strategy_summary(strategy),
        items=items,
        estimated_total_bytes=sum(item.estimated_size_bytes or 0 for item in items),
        requires_elevation=any(item.requires_elevation for item in items),
    )


def _validate_plan_item(
    finding: CleanupFinding,
    *,
    strategy: CleanupStrategy,
    safe_paths: SafePathHelper,
) -> None:
    if finding.kind is FindingKind.REGISTRY_KEY:
        msg = f"registry findings are read-only and cannot be planned: {finding.id}"
        raise PlanValidationError(msg)
    if finding.safety is SafetyLevel.READ_ONLY:
        msg = f"read-only findings cannot be planned: {finding.id}"
        raise PlanValidationError(msg)
    if finding.kind not in (
        FindingKind.FILE,
        FindingKind.DIRECTORY,
        FindingKind.RECYCLE_BIN_ITEM,
    ):
        msg = f"unsupported cleanup item kind: {finding.kind.value}"
        raise PlanValidationError(msg)
    if finding.kind is FindingKind.RECYCLE_BIN_ITEM and not _is_recycle_bin_path(
        finding.location,
        safe_paths=safe_paths,
    ):
        msg = f"unsafe recycle bin path for finding {finding.id}: {finding.location}"
        raise PlanValidationError(msg)
    if not safe_paths.is_allowed_cleanup_path(finding.location, strategy.excluded_paths):
        msg = f"unsafe cleanup path for finding {finding.id}: {finding.location}"
        raise PlanValidationError(msg)


def _is_recycle_bin_path(location: str, *, safe_paths: SafePathHelper) -> bool:
    normalized = safe_paths.normalize(location)
    return normalized.endswith("\\$recycle.bin") or "\\$recycle.bin\\" in normalized


def _strategy_summary(strategy: CleanupStrategy) -> dict[str, object]:
    return {
        "version": strategy.version,
        "enabled_categories": tuple(sorted(strategy.enabled_categories)),
        "default_selected_categories": tuple(sorted(strategy.default_selected_categories)),
        "maximum_default_safety": strategy.maximum_default_safety.value,
        "skip_recent_hours": strategy.skip_recent_hours,
        "preview_only": strategy.preview_only,
        "include_third_party": strategy.include_third_party,
        "include_registry_scan": strategy.include_registry_scan,
        "excluded_paths": tuple(sorted(strategy.excluded_paths)),
    }
