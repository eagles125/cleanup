from datetime import UTC, datetime

import pytest
from cleanup_assistant.core.models import (
    CleanupFinding,
    CleanupPlan,
    ExecutionResult,
    ExecutionStatus,
    FindingKind,
    RunLog,
    RunType,
    SafetyLevel,
)

NOW = datetime(2026, 6, 9, 12, 0, tzinfo=UTC)


def make_finding(
    *,
    finding_id: str = "finding-1",
    safety: SafetyLevel = SafetyLevel.SAFE,
    kind: FindingKind = FindingKind.FILE,
    selected_by_default: bool = False,
) -> CleanupFinding:
    return CleanupFinding(
        id=finding_id,
        category_id="windows_temp",
        kind=kind,
        display_name="Old temp file",
        location=r"C:\Windows\Temp\old.tmp",
        estimated_size_bytes=1024,
        safety=safety,
        recommendation="Delete after user confirmation.",
        evidence=("Located in a known temporary directory.",),
        selected_by_default=selected_by_default,
        requires_elevation=False,
        last_modified=NOW,
    )


def test_safety_level_enum_values_match_documented_semantics() -> None:
    assert [level.value for level in SafetyLevel] == [
        "safe",
        "caution",
        "review",
        "read_only",
    ]
    assert SafetyLevel.SAFE.name == "SAFE"
    assert SafetyLevel.CAUTION.name == "CAUTION"
    assert SafetyLevel.REVIEW.name == "REVIEW"
    assert SafetyLevel.READ_ONLY.name == "READ_ONLY"


def test_cleanup_finding_uses_explicit_fields_and_slots() -> None:
    finding = make_finding(safety=SafetyLevel.CAUTION, selected_by_default=True)

    assert finding.id == "finding-1"
    assert finding.category_id == "windows_temp"
    assert finding.kind is FindingKind.FILE
    assert finding.display_name == "Old temp file"
    assert finding.location == r"C:\Windows\Temp\old.tmp"
    assert finding.estimated_size_bytes == 1024
    assert finding.safety is SafetyLevel.CAUTION
    assert finding.recommendation == "Delete after user confirmation."
    assert finding.evidence == ("Located in a known temporary directory.",)
    assert finding.selected_by_default is True
    assert finding.requires_elevation is False
    assert finding.last_modified == NOW

    with pytest.raises(AttributeError):
        finding.undocumented_field = "not allowed"  # type: ignore[attr-defined]


def test_cleanup_plan_records_approved_items_and_summary_fields() -> None:
    safe_file = make_finding()
    elevated_directory = make_finding(
        finding_id="finding-2",
        kind=FindingKind.DIRECTORY,
        safety=SafetyLevel.CAUTION,
    )

    plan = CleanupPlan(
        id="plan-1",
        created_at=NOW,
        strategy_summary={"preview_only": False, "maximum_default_safety": "caution"},
        items=(safe_file, elevated_directory),
        estimated_total_bytes=2048,
        requires_elevation=False,
    )

    assert plan.id == "plan-1"
    assert plan.created_at == NOW
    assert plan.strategy_summary["maximum_default_safety"] == "caution"
    assert plan.items == (safe_file, elevated_directory)
    assert plan.estimated_total_bytes == 2048
    assert plan.requires_elevation is False


def test_execution_result_and_run_log_capture_structured_status_counts() -> None:
    result = ExecutionResult(
        finding_id="finding-1",
        status=ExecutionStatus.COMPLETED,
        bytes_freed=1024,
        message="Deleted.",
        error_code=None,
    )
    log = RunLog(
        run_id="run-1",
        run_type=RunType.CLEANUP,
        started_at=NOW,
        finished_at=NOW,
        strategy_summary={"preview_only": False},
        totals={
            "status": {
                ExecutionStatus.COMPLETED.value: 1,
                ExecutionStatus.SKIPPED.value: 0,
                ExecutionStatus.FAILED.value: 0,
            },
            "safety": {SafetyLevel.SAFE.value: 1},
            "bytes_freed": 1024,
        },
        events=(
            {
                "event": "item_completed",
                "finding_id": result.finding_id,
                "bytes_freed": result.bytes_freed,
            },
        ),
    )

    assert result.status is ExecutionStatus.COMPLETED
    assert result.bytes_freed == 1024
    assert log.run_type is RunType.CLEANUP
    assert log.totals["status"][ExecutionStatus.COMPLETED.value] == 1
    assert log.totals["bytes_freed"] == 1024
    assert log.events[0]["finding_id"] == "finding-1"
