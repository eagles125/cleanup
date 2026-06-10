from datetime import UTC, datetime

import pytest

from cleanup_assistant.core.models import (
    CleanupFinding,
    CleanupPlan,
    CleanupStrategy,
    FindingKind,
    SafetyLevel,
)
from cleanup_assistant.core.planner import PlanValidationError, create_cleanup_plan

NOW = datetime(2026, 6, 9, 12, 0, tzinfo=UTC)


def make_strategy(
    *,
    preview_only: bool = False,
    excluded_paths: frozenset[str] = frozenset(),
) -> CleanupStrategy:
    return CleanupStrategy(
        version=1,
        enabled_categories=frozenset({"windows_temp", "registry"}),
        default_selected_categories=frozenset({"windows_temp"}),
        maximum_default_safety=SafetyLevel.CAUTION,
        skip_recent_hours=24,
        preview_only=preview_only,
        include_third_party=True,
        include_registry_scan=True,
        excluded_paths=excluded_paths,
    )


def make_finding(
    finding_id: str,
    *,
    kind: FindingKind = FindingKind.FILE,
    safety: SafetyLevel = SafetyLevel.SAFE,
    category_id: str = "windows_temp",
    location: str = r"C:\Windows\Temp\old.tmp",
    selected_by_default: bool = True,
) -> CleanupFinding:
    return CleanupFinding(
        id=finding_id,
        category_id=category_id,
        kind=kind,
        display_name=finding_id,
        location=location,
        estimated_size_bytes=256,
        safety=safety,
        recommendation="Delete only after final confirmation.",
        evidence=("Planner test fixture.",),
        selected_by_default=selected_by_default,
        requires_elevation=False,
        last_modified=NOW,
    )


def test_planner_builds_plan_for_confirmed_file_directory_and_recycle_bin_findings() -> None:
    file_finding = make_finding("safe-file")
    directory_finding = make_finding(
        "caution-directory",
        kind=FindingKind.DIRECTORY,
        safety=SafetyLevel.CAUTION,
    )
    recycle_bin_finding = make_finding(
        "recycle-bin-item",
        kind=FindingKind.RECYCLE_BIN_ITEM,
        category_id="recycle_bin",
        location=r"C:\$Recycle.Bin\S-1-5-21-test\$R12345.tmp",
    )

    plan = create_cleanup_plan(
        (file_finding, directory_finding, recycle_bin_finding),
        strategy=make_strategy(),
        confirmed=True,
        now=NOW,
    )

    assert plan.items == (file_finding, directory_finding, recycle_bin_finding)
    assert plan.estimated_total_bytes == 768
    assert plan.requires_elevation is False


def test_planner_allows_windows_temp_but_rejects_other_protected_windows_paths() -> None:
    windows_temp = make_finding("windows-temp", location=r"C:\Windows\Temp\old.tmp")
    protected_windows = make_finding(
        "windows-system32",
        location=r"C:\Windows\System32\drivers\etc\hosts",
    )

    plan = create_cleanup_plan(
        (windows_temp,),
        strategy=make_strategy(),
        confirmed=True,
        now=NOW,
    )

    assert plan.items == (windows_temp,)
    with pytest.raises(PlanValidationError, match="unsafe cleanup path"):
        create_cleanup_plan(
            (protected_windows,),
            strategy=make_strategy(),
            confirmed=True,
            now=NOW,
        )


@pytest.mark.parametrize(
    "location",
    [
        r"C:\\",
        r"relative\cache.tmp",
        r"C:\Protected\cache.tmp",
        r"C:\Windows\Temp\..\System32\drivers\etc\hosts",
        "",
    ],
)
def test_planner_rejects_drive_roots_relative_excluded_and_empty_paths(location: str) -> None:
    finding = make_finding("unsafe-path", location=location)

    with pytest.raises(PlanValidationError, match="unsafe cleanup path"):
        create_cleanup_plan(
            (finding,),
            strategy=make_strategy(excluded_paths=frozenset({r"C:\Protected"})),
            confirmed=True,
            now=NOW,
        )


def test_planner_rejects_registry_findings_even_when_selected() -> None:
    registry_finding = make_finding(
        "registry-key",
        kind=FindingKind.REGISTRY_KEY,
        safety=SafetyLevel.READ_ONLY,
        category_id="registry",
        location=r"HKCU\Software\StaleApp",
    )

    with pytest.raises(PlanValidationError, match="registry|read-only"):
        create_cleanup_plan(
            (registry_finding,),
            strategy=make_strategy(),
            confirmed=True,
            now=NOW,
        )


def test_planner_rejects_read_only_file_findings() -> None:
    read_only_file = make_finding("read-only-file", safety=SafetyLevel.READ_ONLY)

    with pytest.raises(PlanValidationError, match="read-only"):
        create_cleanup_plan(
            (read_only_file,),
            strategy=make_strategy(),
            confirmed=True,
            now=NOW,
        )


def test_cleanup_plan_model_rejects_read_only_registry_bypass() -> None:
    registry_finding = make_finding(
        "registry-key",
        kind=FindingKind.REGISTRY_KEY,
        safety=SafetyLevel.READ_ONLY,
        category_id="registry",
        location=r"HKCU\Software\StaleApp",
    )

    with pytest.raises(ValueError, match="cannot contain"):
        CleanupPlan(
            id="plan-bypass",
            created_at=NOW,
            strategy_summary={"preview_only": False},
            items=(registry_finding,),
            estimated_total_bytes=0,
            requires_elevation=False,
        )


def test_planner_rejects_plan_creation_when_preview_only_is_enabled() -> None:
    safe_file = make_finding("safe-file")

    with pytest.raises(PlanValidationError, match="preview"):
        create_cleanup_plan(
            (safe_file,),
            strategy=make_strategy(preview_only=True),
            confirmed=True,
            now=NOW,
        )
