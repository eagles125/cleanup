"""Qt worker helpers shared by scan and cleanup UI workflows."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from threading import Event
from typing import Any, TypeVar
from uuid import uuid4

from cleanup_assistant.core.executor import CleanupExecutionReport, CleanupExecutor
from cleanup_assistant.core.logging_store import JsonLinesLogStore
from cleanup_assistant.core.models import (
    CleanupFinding,
    CleanupPlan,
    CleanupStrategy,
    ExecutionResult,
    ExecutionStatus,
    RunLog,
    RunType,
)
from cleanup_assistant.core.planner import create_cleanup_plan
from cleanup_assistant.core.scanner import ScanOrchestrator
from cleanup_assistant.plugins.contract import CleanupPlugin

try:
    from PySide6.QtCore import QObject, Signal
except ImportError:  # pragma: no cover - keeps core imports usable without Qt installed.
    QObject = object  # type: ignore[assignment,misc]

    class Signal:  # type: ignore[no-redef]
        def __init__(self, *args: object) -> None:
            self._subscribers: list[object] = []

        def emit(self, *args: object) -> None:
            return None


T = TypeVar("T")


@dataclass(slots=True)
class CancellationToken:
    """Thread-safe cancellation token for worker loops."""

    _event: Event = field(default_factory=Event)

    def cancel(self) -> None:
        self._event.set()

    def is_cancelled(self) -> bool:
        return self._event.is_set()


class WorkerSignals(QObject):
    """Generic worker signal bundle."""

    progress = Signal(int)
    batch = Signal(tuple)
    message = Signal(str)
    error = Signal(str)
    finished = Signal()


class BatchEmitter[T]:
    """Emit iterable items in fixed-size batches."""

    def __init__(self, signal: Any, *, batch_size: int = 100) -> None:
        if batch_size <= 0:
            msg = "batch_size must be > 0"
            raise ValueError(msg)
        self._signal = signal
        self._batch_size = batch_size
        self._buffer: list[T] = []

    def add(self, item: T) -> None:
        self._buffer.append(item)
        if len(self._buffer) >= self._batch_size:
            self.flush()

    def extend(self, items: Iterable[T]) -> None:
        for item in items:
            self.add(item)

    def flush(self) -> None:
        if not self._buffer:
            return
        batch = tuple(self._buffer)
        self._buffer.clear()
        self._signal.emit(batch)


class ScanWorker:
    """Run scan orchestration off the UI thread and emit result batches."""

    def __init__(
        self,
        *,
        orchestrator: ScanOrchestrator | None = None,
        plugins: Iterable[CleanupPlugin] = (),
        strategy: CleanupStrategy,
        batch_size: int = 100,
        cancellation_token: CancellationToken | None = None,
        signals: WorkerSignals | None = None,
        clock: Any = None,
        environ: Any = None,
        safe_paths: Any = None,
    ) -> None:
        self.signals = signals or WorkerSignals()
        self.cancellation_token = cancellation_token or CancellationToken()
        self.strategy = strategy
        self.orchestrator = orchestrator or ScanOrchestrator(
            plugins=plugins,
            batch_size=batch_size,
            clock=clock,
            environ=environ,
            safe_paths=safe_paths,
        )

    def cancel(self) -> None:
        self.cancellation_token.cancel()

    def run(self) -> None:
        try:
            for batch in self.scan_batches():
                if self.cancellation_token.is_cancelled():
                    break
                self.signals.batch.emit(batch)
        except Exception as exc:  # pragma: no cover - defensive UI boundary.
            self.signals.error.emit(str(exc))
        finally:
            self.signals.finished.emit()

    def scan_batches(self) -> Iterable[tuple[CleanupFinding, ...]]:
        return self.orchestrator.scan(
            strategy=self.strategy,
            cancellation_token=self.cancellation_token,
        )


class CleanupWorker:
    """Execute a confirmed cleanup plan with cancellation-aware result synthesis."""

    def __init__(
        self,
        *,
        findings: tuple[CleanupFinding, ...],
        strategy: CleanupStrategy,
        executor: CleanupExecutor | None = None,
        log_store: JsonLinesLogStore | None = None,
        cancellation_token: CancellationToken | None = None,
        clock: Any = None,
    ) -> None:
        self.findings = findings
        self.strategy = strategy
        self.executor = executor or CleanupExecutor(clock=clock)
        self.log_store = log_store
        self.cancellation_token = cancellation_token or CancellationToken()
        self.clock = clock

    def cancel(self) -> None:
        self.cancellation_token.cancel()

    def execute_report(self) -> CleanupExecutionReport:
        plan = create_cleanup_plan(
            self.findings,
            strategy=self.strategy,
            confirmed=True,
            now=self._now(),
        )
        started_at = self._now()
        results: list[ExecutionResult] = []
        for finding in plan.items:
            if self.cancellation_token.is_cancelled():
                break
            item_plan = CleanupPlan(
                id=plan.id,
                created_at=plan.created_at,
                strategy_summary=plan.strategy_summary,
                items=(finding,),
                estimated_total_bytes=finding.estimated_size_bytes or 0,
                requires_elevation=finding.requires_elevation,
            )
            item_report = self.executor.execute(item_plan)
            results.extend(item_report.results)
        final_report = self._apply_cancellation(
            plan,
            results=tuple(results),
            started_at=started_at,
        )
        if self.log_store is not None:
            self.log_store.append(final_report.run_log)
        return final_report

    def _apply_cancellation(
        self,
        plan: CleanupPlan,
        *,
        results: tuple[ExecutionResult, ...],
        started_at: datetime,
    ) -> CleanupExecutionReport:
        completed_ids = {result.finding_id for result in results}
        cancelled_findings = tuple(
            finding for finding in plan.items if finding.id not in completed_ids
        )
        if cancelled_findings:
            results = results + tuple(
                ExecutionResult(
                    finding_id=finding.id,
                    status=ExecutionStatus.CANCELLED,
                    bytes_freed=0,
                    message="Cleanup cancelled before execution.",
                    error_code="cancelled",
                )
                for finding in cancelled_findings
            )
        return self._build_report(plan, results=results, started_at=started_at)

    def _build_report(
        self,
        plan: CleanupPlan,
        *,
        results: tuple[ExecutionResult, ...],
        started_at: datetime,
    ) -> CleanupExecutionReport:
        bytes_freed = sum(result.bytes_freed or 0 for result in results)
        events = [
            {
                "event": f"item_{result.status.value}",
                "finding_id": result.finding_id,
                "status": result.status.value,
                "bytes_freed": result.bytes_freed,
                "message": result.message,
                "error_code": result.error_code,
            }
            for result in results
        ]
        run_log = RunLog(
            run_id=f"run-{uuid4()}",
            run_type=RunType.CLEANUP,
            started_at=started_at,
            finished_at=self._now(),
            strategy_summary=plan.strategy_summary,
            totals={
                "status": _status_counts(results),
                "safety": _safety_counts(plan.items),
                "bytes_freed": bytes_freed,
            },
            events=tuple(events),
        )
        return CleanupExecutionReport(results=results, run_log=run_log)

    def _now(self) -> datetime:
        if self.clock is None:
            return datetime.now()
        return self.clock()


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
