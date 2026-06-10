"""JSON Lines persistence for structured run logs."""

from __future__ import annotations

import json
from collections import deque
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass, is_dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any

from cleanup_assistant.core.models import RunLog, RunType


class JsonLinesLogStore:
    """Append and read cleanup run logs as JSON Lines."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def append(self, run_log: RunLog) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(to_jsonable(run_log), ensure_ascii=False, sort_keys=True))
            file.write("\n")

    def iter_logs(self) -> Iterable[Mapping[str, Any]]:
        if not self.path.exists():
            return
        with self.path.open(encoding="utf-8") as file:
            for line in file:
                stripped = line.strip()
                if stripped:
                    try:
                        entry = json.loads(stripped)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(entry, Mapping):
                        yield entry

    def latest(self, *, limit: int) -> tuple[Mapping[str, Any], ...]:
        if limit <= 0:
            return ()
        return tuple(deque(self.iter_logs(), maxlen=limit))

    def latest_summaries(self, *, limit: int) -> tuple[RunLogSummary, ...]:
        """Return newest run summaries first."""

        return tuple(
            summarize_log_entry(entry, log_path=self.path)
            for entry in reversed(self.latest(limit=limit))
        )

    def summary_totals(self, *, limit: int) -> dict[str, int]:
        """Aggregate status totals across the latest run summaries."""

        totals = {
            "runs": 0,
            "completed": 0,
            "skipped": 0,
            "failed": 0,
            "cancelled": 0,
            "bytes_freed": 0,
        }
        for summary in self.latest_summaries(limit=limit):
            totals["runs"] += 1
            totals["completed"] += summary.completed_count
            totals["skipped"] += summary.skipped_count
            totals["failed"] += summary.failed_count
            totals["cancelled"] += summary.cancelled_count
            totals["bytes_freed"] += summary.bytes_freed
        return totals


@dataclass(frozen=True, slots=True)
class RunLogSummary:
    """UI-friendly summary of one persisted run log."""

    run_id: str
    run_type: RunType
    started_at: str
    finished_at: str
    completed_count: int
    skipped_count: int
    failed_count: int
    cancelled_count: int
    bytes_freed: int
    problem_events: tuple[str, ...]
    log_path: Path


def summarize_log_entry(entry: Mapping[str, Any], *, log_path: Path) -> RunLogSummary:
    """Convert a persisted JSON entry into a bounded display summary."""

    totals = _mapping_value(entry.get("totals"))
    status = _mapping_value(totals.get("status"))
    return RunLogSummary(
        run_id=str(entry.get("run_id", "")),
        run_type=_run_type_or_cleanup(entry.get("run_type")),
        started_at=str(entry.get("started_at", "")),
        finished_at=str(entry.get("finished_at", "")),
        completed_count=_int_value(status.get("completed")),
        skipped_count=_int_value(status.get("skipped")),
        failed_count=_int_value(status.get("failed")),
        cancelled_count=_int_value(status.get("cancelled")),
        bytes_freed=_int_value(totals.get("bytes_freed")),
        problem_events=_problem_events(entry.get("events")),
        log_path=log_path,
    )


def to_jsonable(value: Any) -> Any:
    """Convert domain values into JSON-serializable primitives."""

    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime):
        return value.isoformat()
    if is_dataclass(value) and not isinstance(value, type):
        return {key: to_jsonable(item) for key, item in asdict(value).items()}
    if isinstance(value, Mapping):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, tuple | list | frozenset | set):
        return [to_jsonable(item) for item in value]
    return value


def run_type_from_json(value: str) -> RunType:
    """Parse a run type from stored JSON."""

    return RunType(value)


def _run_type_or_cleanup(value: object) -> RunType:
    if isinstance(value, str):
        try:
            return run_type_from_json(value)
        except ValueError:
            return RunType.CLEANUP
    return RunType.CLEANUP


def _mapping_value(value: object) -> Mapping[str, Any]:
    if isinstance(value, Mapping):
        return value
    return {}


def _int_value(value: object) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    return 0


def _problem_events(events: object) -> tuple[str, ...]:
    if not isinstance(events, list | tuple):
        return ()
    summaries: list[str] = []
    for event in events:
        if not isinstance(event, Mapping):
            continue
        status = str(event.get("status", ""))
        if status not in {"failed", "skipped", "cancelled"}:
            continue
        finding_id = str(event.get("finding_id", ""))
        message = str(event.get("message", ""))
        error_code = str(event.get("error_code", "") or "")
        suffix = f" ({error_code})" if error_code else ""
        summaries.append(f"{finding_id}: {status} - {message}{suffix}")
    return tuple(summaries)
