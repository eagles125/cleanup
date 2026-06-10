from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from cleanup_assistant.core.executor import CleanupExecutor
from cleanup_assistant.core.logging_store import JsonLinesLogStore
from cleanup_assistant.core.models import (
    CleanupFinding,
    CleanupStrategy,
    ExecutionStatus,
    FindingKind,
    SafetyLevel,
)
from cleanup_assistant.ui.workers import CancellationToken, CleanupWorker

NOW = datetime(2026, 6, 10, 10, 0, tzinfo=UTC)


def make_strategy() -> CleanupStrategy:
    return CleanupStrategy(
        version=1,
        enabled_categories=frozenset({"user_temp"}),
        default_selected_categories=frozenset({"user_temp"}),
        maximum_default_safety=SafetyLevel.CAUTION,
        skip_recent_hours=24,
        preview_only=False,
        include_third_party=True,
        include_registry_scan=True,
    )


def make_finding(finding_id: str, path: Path) -> CleanupFinding:
    return CleanupFinding(
        id=finding_id,
        category_id="user_temp",
        kind=FindingKind.FILE,
        display_name=path.name,
        location=str(path),
        estimated_size_bytes=path.stat().st_size,
        safety=SafetyLevel.SAFE,
        recommendation="Delete after confirmation.",
        evidence=("Cleanup worker fixture.",),
        selected_by_default=True,
        requires_elevation=False,
        last_modified=NOW,
    )


def test_cleanup_worker_cancels_remaining_items_and_persists_log(tmp_path: Path) -> None:
    first = tmp_path / "Users" / "Ada" / "AppData" / "Local" / "Temp" / "first.tmp"
    second = tmp_path / "Users" / "Ada" / "AppData" / "Local" / "Temp" / "second.tmp"
    first.parent.mkdir(parents=True)
    first.write_bytes(b"a" * 64)
    second.write_bytes(b"b" * 32)

    cancellation_token = CancellationToken()

    def delete_path(path: Path) -> int:
        size = path.stat().st_size
        path.unlink()
        cancellation_token.cancel()
        return size

    log_store = JsonLinesLogStore(tmp_path / "logs" / "runs.jsonl")
    worker = CleanupWorker(
        findings=(make_finding("first", first), make_finding("second", second)),
        strategy=make_strategy(),
        executor=CleanupExecutor(delete_path=delete_path, clock=lambda: NOW),
        log_store=log_store,
        cancellation_token=cancellation_token,
        clock=lambda: NOW,
    )

    report = worker.execute_report()
    persisted = log_store.latest(limit=1)

    assert [result.status for result in report.results] == [
        ExecutionStatus.COMPLETED,
        ExecutionStatus.CANCELLED,
    ]
    assert first.exists() is False
    assert second.exists() is True
    assert persisted[0]["totals"]["status"] == {
        ExecutionStatus.COMPLETED.value: 1,
        ExecutionStatus.CANCELLED.value: 1,
    }
