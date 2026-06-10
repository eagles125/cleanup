import collections
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from cleanup_assistant.core import logging_store
from cleanup_assistant.core.logging_store import JsonLinesLogStore
from cleanup_assistant.core.models import RunLog, RunType

NOW = datetime(2026, 6, 10, 11, 0, tzinfo=UTC)


def test_iter_logs_skips_bad_json_lines(tmp_path: Path) -> None:
    log_path = tmp_path / "runs.jsonl"
    log_path.write_text(
        '\n{"run_id": "good-1"}\nnot-json\n{"run_id": "good-2"}\n',
        encoding="utf-8",
    )

    logs = tuple(JsonLinesLogStore(log_path).iter_logs())

    assert [log["run_id"] for log in logs] == ["good-1", "good-2"]


def test_latest_uses_bounded_deque(monkeypatch: Any, tmp_path: Path) -> None:
    seen_maxlen: list[int | None] = []

    def spy_deque(iterable: Iterable[object] = (), maxlen: int | None = None) -> collections.deque:
        seen_maxlen.append(maxlen)
        return collections.deque(iterable, maxlen=maxlen)

    monkeypatch.setattr(logging_store, "deque", spy_deque)
    log_path = tmp_path / "runs.jsonl"
    log_path.write_text(
        "\n".join(f'{{"run_id": "run-{index}"}}' for index in range(5)),
        encoding="utf-8",
    )

    latest = JsonLinesLogStore(log_path).latest(limit=2)

    assert seen_maxlen == [2]
    assert [log["run_id"] for log in latest] == ["run-3", "run-4"]


def make_run_log(
    run_id: str,
    *,
    run_type: RunType = RunType.CLEANUP,
    completed: int = 0,
    skipped: int = 0,
    failed: int = 0,
    cancelled: int = 0,
    bytes_freed: int = 0,
    events: tuple[dict[str, object], ...] = (),
) -> RunLog:
    return RunLog(
        run_id=run_id,
        run_type=run_type,
        started_at=NOW,
        finished_at=NOW,
        strategy_summary={"enabled_categories": ("user_temp",)},
        totals={
            "status": {
                "completed": completed,
                "skipped": skipped,
                "failed": failed,
                "cancelled": cancelled,
            },
            "bytes_freed": bytes_freed,
        },
        events=events,
    )


def test_latest_summaries_returns_newest_first_with_failure_details(tmp_path: Path) -> None:
    store = JsonLinesLogStore(tmp_path / "runs.jsonl")
    store.append(make_run_log("older-scan", run_type=RunType.SCAN, completed=3))
    store.append(
        make_run_log(
            "newer-cleanup",
            completed=2,
            skipped=1,
            failed=1,
            bytes_freed=512,
            events=(
                {
                    "event": "item_failed",
                    "finding_id": "locked-cache",
                    "status": "failed",
                    "message": "file is locked",
                    "error_code": "permission_denied",
                },
                {
                    "event": "item_skipped",
                    "finding_id": "gone-cache",
                    "status": "skipped",
                    "message": "Path was already gone.",
                    "error_code": "not_found",
                },
            ),
        )
    )

    summaries = store.latest_summaries(limit=2)

    assert [summary.run_id for summary in summaries] == ["newer-cleanup", "older-scan"]
    assert summaries[0].run_type is RunType.CLEANUP
    assert summaries[0].completed_count == 2
    assert summaries[0].skipped_count == 1
    assert summaries[0].failed_count == 1
    assert summaries[0].bytes_freed == 512
    assert summaries[0].problem_events == (
        "locked-cache: failed - file is locked (permission_denied)",
        "gone-cache: skipped - Path was already gone. (not_found)",
    )


def test_log_store_summary_totals_aggregates_latest_runs(tmp_path: Path) -> None:
    store = JsonLinesLogStore(tmp_path / "runs.jsonl")
    store.append(make_run_log("run-1", completed=2, failed=1, bytes_freed=100))
    store.append(make_run_log("run-2", completed=1, skipped=2, cancelled=1, bytes_freed=50))

    totals = store.summary_totals(limit=10)

    assert totals == {
        "runs": 2,
        "completed": 3,
        "skipped": 2,
        "failed": 1,
        "cancelled": 1,
        "bytes_freed": 150,
    }
