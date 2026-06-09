from datetime import UTC, datetime
from pathlib import Path

from cleanup_assistant.core.executor import CleanupExecutor
from cleanup_assistant.core.models import (
    CleanupFinding,
    CleanupPlan,
    ExecutionStatus,
    FindingKind,
    RunType,
    SafetyLevel,
)

NOW = datetime(2026, 6, 9, 12, 0, tzinfo=UTC)


def make_finding(finding_id: str, path: Path) -> CleanupFinding:
    return CleanupFinding(
        id=finding_id,
        category_id="windows_temp",
        kind=FindingKind.FILE,
        display_name=path.name,
        location=str(path),
        estimated_size_bytes=100,
        safety=SafetyLevel.SAFE,
        recommendation="Delete after confirmation.",
        evidence=("Executor test fixture.",),
        selected_by_default=True,
        requires_elevation=False,
        last_modified=NOW,
    )


def make_plan(items: tuple[CleanupFinding, ...]) -> CleanupPlan:
    return CleanupPlan(
        id="plan-1",
        created_at=NOW,
        strategy_summary={"preview_only": False},
        items=items,
        estimated_total_bytes=sum(item.estimated_size_bytes or 0 for item in items),
        requires_elevation=False,
    )


def test_executor_continues_after_failure_and_logs_completed_skipped_failed(
    tmp_path: Path,
) -> None:
    completed_before = tmp_path / "completed-before.tmp"
    locked = tmp_path / "locked.tmp"
    vanished = tmp_path / "vanished.tmp"
    completed_after = tmp_path / "completed-after.tmp"
    plan = make_plan(
        (
            make_finding("completed-before", completed_before),
            make_finding("locked", locked),
            make_finding("vanished", vanished),
            make_finding("completed-after", completed_after),
        )
    )
    calls: list[str] = []

    def delete_path(path: Path) -> int:
        calls.append(path.name)
        if path == locked:
            raise PermissionError("file is locked")
        if path == vanished:
            raise FileNotFoundError("file disappeared before deletion")
        return 100

    executor = CleanupExecutor(delete_path=delete_path, clock=lambda: NOW)

    report = executor.execute(plan)

    assert calls == [
        "completed-before.tmp",
        "locked.tmp",
        "vanished.tmp",
        "completed-after.tmp",
    ]
    assert [result.status for result in report.results] == [
        ExecutionStatus.COMPLETED,
        ExecutionStatus.FAILED,
        ExecutionStatus.SKIPPED,
        ExecutionStatus.COMPLETED,
    ]
    assert report.run_log.run_type is RunType.CLEANUP
    assert report.run_log.totals["status"] == {
        ExecutionStatus.COMPLETED.value: 2,
        ExecutionStatus.SKIPPED.value: 1,
        ExecutionStatus.FAILED.value: 1,
    }
    assert report.run_log.totals["bytes_freed"] == 200
    assert [event["finding_id"] for event in report.run_log.events] == [
        "completed-before",
        "locked",
        "vanished",
        "completed-after",
    ]
