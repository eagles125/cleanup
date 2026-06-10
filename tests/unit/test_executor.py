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


def make_finding(
    finding_id: str,
    path: Path | str,
    *,
    kind: FindingKind = FindingKind.FILE,
    safety: SafetyLevel = SafetyLevel.SAFE,
) -> CleanupFinding:
    return CleanupFinding(
        id=finding_id,
        category_id="windows_temp",
        kind=kind,
        display_name=Path(path).name,
        location=str(path),
        estimated_size_bytes=100,
        safety=safety,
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
    assert report.run_log.totals["safety"] == {SafetyLevel.SAFE.value: 4}
    assert report.run_log.totals["bytes_freed"] == 200
    assert [event["finding_id"] for event in report.run_log.events] == [
        "completed-before",
        "locked",
        "vanished",
        "completed-after",
    ]


def test_executor_skips_unsafe_paths_before_deleting() -> None:
    calls: list[Path] = []
    plan = make_plan(
        (
            make_finding("drive-root", r"C:\\"),
            make_finding("relative", r"relative\cache.tmp"),
            make_finding("protected", r"C:\Windows\System32\cache.tmp"),
            make_finding("temp-traversal", r"C:\Windows\Temp\..\System32\cache.tmp"),
            make_finding("windows-temp", r"C:\Windows\Temp\cache.tmp"),
        )
    )

    def delete_path(path: Path) -> int:
        calls.append(path)
        return 100

    report = CleanupExecutor(delete_path=delete_path, clock=lambda: NOW).execute(plan)

    assert calls == [Path(r"C:\Windows\Temp\cache.tmp")]
    assert [result.status for result in report.results] == [
        ExecutionStatus.SKIPPED,
        ExecutionStatus.SKIPPED,
        ExecutionStatus.SKIPPED,
        ExecutionStatus.SKIPPED,
        ExecutionStatus.COMPLETED,
    ]
    assert [result.error_code for result in report.results[:4]] == [
        "unsafe_path",
        "unsafe_path",
        "unsafe_path",
        "unsafe_path",
    ]


def test_executor_revalidates_plan_items_before_deleting_when_plan_is_mutated() -> None:
    safe_finding = make_finding("safe", r"C:\Windows\Temp\safe.tmp")
    plan = make_plan((safe_finding,))
    read_only_registry = make_finding(
        "registry",
        r"HKCU\Software\StaleApp",
        kind=FindingKind.REGISTRY_KEY,
        safety=SafetyLevel.READ_ONLY,
    )
    plan.items = (read_only_registry,)
    calls: list[Path] = []

    def delete_path(path: Path) -> int:
        calls.append(path)
        return 100

    report = CleanupExecutor(
        delete_path=delete_path,
        clock=lambda: NOW,
    ).execute(plan)

    assert calls == []
    assert report.results[0].status is ExecutionStatus.SKIPPED
    assert report.results[0].error_code == "unsupported_item"
    assert report.run_log.totals["safety"] == {SafetyLevel.READ_ONLY.value: 1}


def test_executor_uses_recycle_bin_adapter_for_confirmed_recycle_bin_items() -> None:
    recycle_bin_finding = make_finding(
        "recycle-bin-item",
        r"C:\$Recycle.Bin\S-1-5-21-test\$R12345.tmp",
        kind=FindingKind.RECYCLE_BIN_ITEM,
        safety=SafetyLevel.CAUTION,
    )
    plan = make_plan((recycle_bin_finding,))
    file_calls: list[Path] = []
    recycle_bin_calls: list[Path] = []

    def delete_path(path: Path) -> int:
        file_calls.append(path)
        return 100

    def delete_recycle_bin_item(path: Path) -> int:
        recycle_bin_calls.append(path)
        return 64

    report = CleanupExecutor(
        delete_path=delete_path,
        delete_recycle_bin_item=delete_recycle_bin_item,
        clock=lambda: NOW,
    ).execute(plan)

    assert file_calls == []
    assert recycle_bin_calls == [Path(r"C:\$Recycle.Bin\S-1-5-21-test\$R12345.tmp")]
    assert report.results[0].status is ExecutionStatus.COMPLETED
    assert report.results[0].bytes_freed == 64
