"""Safe file deletion executor for confirmed cleanup plans."""

from __future__ import annotations

import shutil
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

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
from cleanup_assistant.core.paths import SafePathHelper


@dataclass(slots=True)
class CleanupExecutionReport:
    """Execution report containing item results and a structured run log."""

    results: tuple[ExecutionResult, ...]
    run_log: RunLog


DeletePath = Callable[[Path], int]


class CleanupExecutor:
    """Execute a confirmed cleanup plan without stopping on item failures."""

    def __init__(
        self,
        *,
        delete_path: DeletePath | None = None,
        delete_recycle_bin_item: DeletePath | None = None,
        clock: Callable[[], datetime] | None = None,
        safe_paths: SafePathHelper | None = None,
    ) -> None:
        self._delete_path = delete_path or _delete_path
        self._delete_recycle_bin_item = delete_recycle_bin_item or _delete_path
        self._clock = clock or (lambda: datetime.now(UTC))
        self._safe_paths = safe_paths or SafePathHelper.default()

    def execute(self, plan: CleanupPlan) -> CleanupExecutionReport:
        started_at = self._clock()
        results: list[ExecutionResult] = []
        events: list[dict[str, object]] = []
        bytes_freed = 0

        for finding in plan.items:
            result = self._execute_one(finding=finding, excluded_paths=_excluded_paths(plan))
            results.append(result)
            if result.status is ExecutionStatus.COMPLETED:
                bytes_freed += result.bytes_freed or 0
            events.append(
                {
                    "event": f"item_{result.status.value}",
                    "finding_id": finding.id,
                    "status": result.status.value,
                    "bytes_freed": result.bytes_freed,
                    "message": result.message,
                    "error_code": result.error_code,
                }
            )

        finished_at = self._clock()
        run_log = RunLog(
            run_id=f"run-{uuid4()}",
            run_type=RunType.CLEANUP,
            started_at=started_at,
            finished_at=finished_at,
            strategy_summary=plan.strategy_summary,
            totals={
                "status": _status_counts(tuple(results)),
                "safety": _safety_counts(plan.items),
                "bytes_freed": bytes_freed,
            },
            events=tuple(events),
        )
        return CleanupExecutionReport(results=tuple(results), run_log=run_log)

    def _execute_one(
        self,
        *,
        finding: CleanupFinding,
        excluded_paths: frozenset[str],
    ) -> ExecutionResult:
        if finding.kind not in (
            FindingKind.FILE,
            FindingKind.DIRECTORY,
            FindingKind.RECYCLE_BIN_ITEM,
        ):
            return ExecutionResult(
                finding_id=finding.id,
                status=ExecutionStatus.SKIPPED,
                bytes_freed=0,
                message="Cleanup item kind is not executable.",
                error_code="unsupported_item",
            )
        if finding.safety is SafetyLevel.READ_ONLY:
            return ExecutionResult(
                finding_id=finding.id,
                status=ExecutionStatus.SKIPPED,
                bytes_freed=0,
                message="Read-only cleanup item is not executable.",
                error_code="unsupported_item",
            )

        path = Path(finding.location)
        if not self._safe_paths.is_allowed_cleanup_path(path, excluded_paths):
            return ExecutionResult(
                finding_id=finding.id,
                status=ExecutionStatus.SKIPPED,
                bytes_freed=0,
                message="Unsafe cleanup path was skipped.",
                error_code="unsafe_path",
            )

        try:
            delete_path = (
                self._delete_recycle_bin_item
                if finding.kind is FindingKind.RECYCLE_BIN_ITEM
                else self._delete_path
            )
            bytes_freed = delete_path(path)
        except FileNotFoundError:
            return ExecutionResult(
                finding_id=finding.id,
                status=ExecutionStatus.SKIPPED,
                bytes_freed=0,
                message="Path was already gone.",
                error_code="not_found",
            )
        except PermissionError as exc:
            return ExecutionResult(
                finding_id=finding.id,
                status=ExecutionStatus.FAILED,
                bytes_freed=0,
                message=str(exc),
                error_code="permission_denied",
            )
        except OSError as exc:
            return ExecutionResult(
                finding_id=finding.id,
                status=ExecutionStatus.FAILED,
                bytes_freed=0,
                message=str(exc),
                error_code=exc.__class__.__name__,
            )
        return ExecutionResult(
            finding_id=finding.id,
            status=ExecutionStatus.COMPLETED,
            bytes_freed=bytes_freed,
            message="Deleted.",
            error_code=None,
        )


def _status_counts(results: tuple[ExecutionResult, ...]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for result in results:
        counts[result.status.value] = counts.get(result.status.value, 0) + 1
    return counts


def _safety_counts(findings: tuple[CleanupFinding, ...]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for finding in findings:
        counts[finding.safety.value] = counts.get(finding.safety.value, 0) + 1
    return counts


def _excluded_paths(plan: CleanupPlan) -> frozenset[str]:
    raw_paths = plan.strategy_summary.get("excluded_paths", ())
    if not isinstance(raw_paths, list | tuple | set | frozenset):
        return frozenset()
    return frozenset(str(path) for path in raw_paths)


def _delete_path(path: Path) -> int:
    if not path.exists():
        raise FileNotFoundError(path)
    size = _estimate_path_size(path)
    if path.is_dir():
        shutil.rmtree(path)
    else:
        path.unlink()
    return size


def _estimate_path_size(path: Path) -> int:
    if path.is_file():
        return path.stat().st_size
    total = 0
    for child in path.rglob("*"):
        if child.is_file():
            total += child.stat().st_size
    return total
