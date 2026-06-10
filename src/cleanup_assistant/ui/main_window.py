"""Main application window for the cleanup assistant."""

from __future__ import annotations

import os
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from typing import Protocol

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from cleanup_assistant.config.store import JsonStrategyStore
from cleanup_assistant.core.executor import CleanupExecutionReport, CleanupExecutor
from cleanup_assistant.core.logging_store import JsonLinesLogStore
from cleanup_assistant.core.models import CleanupFinding, CleanupStrategy, ExecutionStatus
from cleanup_assistant.core.paths import log_file_path
from cleanup_assistant.core.planner import PlanValidationError
from cleanup_assistant.plugins.loader import load_plugins
from cleanup_assistant.ui.log_panel import LogPanel
from cleanup_assistant.ui.results_panel import ResultsPanel
from cleanup_assistant.ui.strategy_panel import StrategyPanel
from cleanup_assistant.ui.workers import CleanupWorker, ScanWorker

BUILTIN_PLUGIN_MODULES = (
    "cleanup_assistant.plugins.builtins.temp_files",
    "cleanup_assistant.plugins.builtins.recycle_bin",
    "cleanup_assistant.plugins.builtins.browser_cache",
    "cleanup_assistant.plugins.builtins.app_cache",
    "cleanup_assistant.plugins.builtins.logs",
    "cleanup_assistant.plugins.builtins.crash_dumps",
    "cleanup_assistant.plugins.builtins.update_leftovers",
    "cleanup_assistant.plugins.builtins.installer_cache",
    "cleanup_assistant.plugins.builtins.thumbnails",
    "cleanup_assistant.plugins.registry",
)


class ScanWorkerLike(Protocol):
    """Small interface used by main-window scan integration."""

    def cancel(self) -> None:
        """Request cancellation."""

    def scan_batches(self) -> Iterable[tuple[CleanupFinding, ...]]:
        """Return scan result batches."""


CleanupRunner = Callable[
    [tuple[CleanupFinding, ...], CleanupStrategy],
    CleanupExecutionReport | None,
]


class CleanupWorkerLike(Protocol):
    """Small interface used by main-window cleanup integration."""

    def cancel(self) -> None:
        """Request cancellation."""

    def execute_report(self) -> CleanupExecutionReport:
        """Run the cleanup workflow and return its report."""


class ScanThread(QThread):
    """Run scan iteration outside the UI thread."""

    batch_ready = Signal(tuple)
    scan_error = Signal(str)

    def __init__(self, worker: ScanWorkerLike, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._worker = worker

    def run(self) -> None:
        try:
            for batch in self._worker.scan_batches():
                self.batch_ready.emit(batch)
        except Exception as exc:  # pragma: no cover - defensive thread boundary.
            self.scan_error.emit(str(exc))


class CleanupThread(QThread):
    """Run cleanup execution outside the UI thread."""

    cleanup_ready = Signal(object)
    cleanup_error = Signal(str)

    def __init__(self, worker: CleanupWorkerLike, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._worker = worker

    def run(self) -> None:
        try:
            self.cleanup_ready.emit(self._worker.execute_report())
        except Exception as exc:  # pragma: no cover - defensive thread boundary.
            self.cleanup_error.emit(str(exc))


class MainWindow(QMainWindow):
    """Top-level Qt window currently focused on strategy configuration."""

    def __init__(
        self,
        strategy: CleanupStrategy,
        *,
        save_strategy: Callable[[CleanupStrategy], None] | None = None,
        scan_worker_factory: Callable[[CleanupStrategy], ScanWorkerLike] | None = None,
        cleanup_runner: CleanupRunner | None = None,
        cleanup_worker_factory: (
            Callable[[tuple[CleanupFinding, ...], CleanupStrategy], CleanupWorkerLike] | None
        ) = None,
        log_store: JsonLinesLogStore | None = None,
        initial_status: str | None = None,
        parent: QMainWindow | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Windows 清理助手")
        self._save_strategy = save_strategy
        self._scan_worker_factory = scan_worker_factory or self._default_scan_worker
        self._cleanup_runner = cleanup_runner or self._default_cleanup_runner
        self._use_custom_cleanup_runner = cleanup_runner is not None
        self._cleanup_worker_factory = cleanup_worker_factory or self._default_cleanup_worker
        self._log_store = log_store or JsonLinesLogStore(log_file_path())
        self._scan_worker: ScanWorkerLike | None = None
        self._scan_thread: ScanThread | None = None
        self._cleanup_worker: CleanupWorkerLike | None = None
        self._cleanup_thread: CleanupThread | None = None
        self._scan_findings: list[CleanupFinding] = []
        self._scan_failed = False
        self._cleanup_report: CleanupExecutionReport | None = None
        self._cleanup_failed = False

        self.tabs = QTabWidget()
        self.strategy_panel = StrategyPanel(strategy)
        self.strategy_panel.save_button.clicked.connect(self.save_strategy)
        self.tabs.addTab(self.strategy_panel, "策略")
        self.results_panel = ResultsPanel()
        self.start_scan_button = QPushButton("开始扫描")
        self.start_scan_button.setObjectName("startScanButton")
        self.start_scan_button.clicked.connect(self.start_scan)
        self.run_cleanup_button = QPushButton("执行清理")
        self.run_cleanup_button.setObjectName("runCleanupButton")
        self.run_cleanup_button.clicked.connect(self.run_cleanup)
        self.results_panel.cancel_scan_button.clicked.connect(self.cancel_scan)
        self.tabs.addTab(self._build_scan_page(), "结果")
        self.log_panel = LogPanel(store=self._log_store)
        self.tabs.addTab(self.log_panel, "日志")
        self.setCentralWidget(self.tabs)
        if initial_status:
            self.statusBar().showMessage(initial_status)

    def save_strategy(self) -> bool:
        """Persist the currently edited strategy when a save callback is configured."""

        if self._save_strategy is None:
            self.statusBar().showMessage("当前没有配置策略保存位置。")
            return False
        try:
            self._save_strategy(self.strategy_panel.strategy())
        except (OSError, ValueError) as exc:
            self.statusBar().showMessage(f"策略保存失败：{exc}")
            return False
        self.statusBar().showMessage("策略已保存。")
        return True

    def start_scan(self) -> None:
        """Start scan worker and stream result batches into the results panel."""

        strategy = self.strategy_panel.strategy()
        worker = self._scan_worker_factory(strategy)
        self._scan_worker = worker
        self._scan_findings = []
        self._scan_failed = False
        self.results_panel.set_findings(())
        if isinstance(worker, ScanWorker):
            self._start_background_scan(worker)
            return
        self._run_scan_synchronously(worker)

    def cancel_scan(self) -> None:
        """Request cancellation for the active scan or cleanup worker."""

        if self._scan_worker is not None:
            self._scan_worker.cancel()
            self.statusBar().showMessage("正在取消扫描。")
        if self._cleanup_worker is not None:
            self._cleanup_worker.cancel()
            self.statusBar().showMessage("正在取消清理。")

    def run_cleanup(self) -> bool:
        """Confirm and submit selected findings into the cleanup workflow."""

        selected_findings = self.results_panel.selected_findings()
        if not selected_findings:
            self.statusBar().showMessage("没有可执行的已选清理项。")
            return False

        strategy = self.strategy_panel.strategy()
        if strategy.preview_only:
            self._report_preview_only_cleanup_blocked()
            return False

        if not self._confirm_cleanup(selected_findings):
            self.statusBar().showMessage("已取消清理。")
            return False

        self._cleanup_report = None
        self._cleanup_failed = False
        self.run_cleanup_button.setEnabled(False)
        self.start_scan_button.setEnabled(False)
        self.results_panel.progress_bar.setRange(0, 0)
        try:
            if self._cleanup_runner is not None and self._uses_custom_cleanup_runner():
                report = self._cleanup_runner(selected_findings, strategy)
                self._handle_cleanup_success(report)
                return True
            worker = self._cleanup_worker_factory(selected_findings, strategy)
        except PlanValidationError as exc:
            self._finish_cleanup_ui()
            self.statusBar().showMessage(f"清理计划校验失败：{exc}")
            return False
        except OSError as exc:
            self._finish_cleanup_ui()
            self.statusBar().showMessage(f"清理执行失败：{exc}")
            return False

        self._cleanup_worker = worker
        if isinstance(worker, CleanupWorker):
            self._start_background_cleanup(worker)
            return True
        self._run_cleanup_synchronously(worker)
        return True

    def _start_background_scan(self, worker: ScanWorkerLike) -> None:
        self.start_scan_button.setEnabled(False)
        self.results_panel.progress_bar.setRange(0, 0)
        self.statusBar().showMessage("正在扫描。")
        self._scan_thread = ScanThread(worker, self)
        self._scan_thread.batch_ready.connect(self._append_scan_batch)
        self._scan_thread.scan_error.connect(self._report_scan_error)
        self._scan_thread.finished.connect(self._finish_scan)
        self._scan_thread.start()

    def _run_scan_synchronously(self, worker: ScanWorkerLike) -> None:
        try:
            for batch in worker.scan_batches():
                self._append_scan_batch(batch)
        except Exception as exc:
            self._report_scan_error(str(exc))
        finally:
            self._finish_scan()

    def _append_scan_batch(self, batch: tuple[CleanupFinding, ...]) -> None:
        self._scan_findings.extend(batch)
        self.results_panel.append_findings(batch)

    def _report_scan_error(self, message: str) -> None:
        self._scan_failed = True
        self.statusBar().showMessage(f"扫描失败：{message}")

    def _finish_scan(self) -> None:
        if self._cleanup_worker is None:
            self.start_scan_button.setEnabled(True)
        self.results_panel.progress_bar.setRange(0, 100)
        self.results_panel.progress_bar.setValue(0)
        if self._scan_failed:
            self.statusBar().showMessage(
                f"扫描结束：发生错误，已保留 {len(self._scan_findings)} 项。"
            )
            return
        self.statusBar().showMessage(f"扫描完成：{len(self._scan_findings)} 项。")

    def _build_scan_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(self.start_scan_button)
        layout.addWidget(self.run_cleanup_button)
        layout.addWidget(self.results_panel)
        return page

    def _default_scan_worker(self, strategy: CleanupStrategy) -> ScanWorker:
        load_result = load_plugins(BUILTIN_PLUGIN_MODULES)
        for failure in load_result.failures:
            self.statusBar().showMessage(f"插件加载失败：{failure.module_name}: {failure.message}")
        return ScanWorker(
            plugins=load_result.plugins,
            strategy=strategy,
            environ=os.environ,
        )

    def _confirm_cleanup(self, findings: tuple[CleanupFinding, ...]) -> bool:
        total_bytes = sum(finding.estimated_size_bytes or 0 for finding in findings)
        response = QMessageBox.question(
            self,
            "确认清理",
            f"将清理 {len(findings)} 项，预计释放 {total_bytes} 字节。是否继续？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        return response == QMessageBox.StandardButton.Yes

    def _report_preview_only_cleanup_blocked(self) -> None:
        message = "当前处于仅预览模式。请在“策略”页取消勾选“仅预览，不执行清理”后再执行清理。"
        self.statusBar().showMessage(message)
        QMessageBox.information(self, "仅预览模式", message)

    def _default_cleanup_runner(
        self,
        findings: tuple[CleanupFinding, ...],
        strategy: CleanupStrategy,
    ) -> CleanupExecutionReport:
        return self._default_cleanup_worker(findings, strategy).execute_report()

    def _default_cleanup_worker(
        self,
        findings: tuple[CleanupFinding, ...],
        strategy: CleanupStrategy,
    ) -> CleanupWorker:
        return CleanupWorker(
            findings=findings,
            strategy=strategy,
            executor=CleanupExecutor(clock=lambda: datetime.now(UTC)),
            log_store=self._log_store,
            clock=lambda: datetime.now(UTC),
        )

    def _start_background_cleanup(self, worker: CleanupWorkerLike) -> None:
        self._cleanup_thread = CleanupThread(worker, self)
        self._cleanup_thread.cleanup_ready.connect(self._handle_cleanup_success)
        self._cleanup_thread.cleanup_error.connect(self._handle_cleanup_error)
        self._cleanup_thread.finished.connect(self._finish_cleanup_ui)
        self._cleanup_thread.start()

    def _run_cleanup_synchronously(self, worker: CleanupWorkerLike) -> None:
        try:
            self._handle_cleanup_success(worker.execute_report())
        except Exception as exc:
            self._handle_cleanup_error(str(exc))
        finally:
            self._finish_cleanup_ui()

    def _handle_cleanup_success(self, report: CleanupExecutionReport | None) -> None:
        self._cleanup_report = report
        if report is None:
            self.statusBar().showMessage("清理已提交。")
            self.log_panel.refresh()
            return
        self._remove_completed_findings(report)
        completed = report.run_log.totals["status"].get("completed", 0)
        failed = report.run_log.totals["status"].get("failed", 0)
        cancelled = report.run_log.totals["status"].get("cancelled", 0)
        bytes_freed = report.run_log.totals["bytes_freed"]
        self.statusBar().showMessage(
            "清理已提交："
            f"完成 {completed} 项，失败 {failed} 项，取消 {cancelled} 项，"
            f"释放 {bytes_freed} 字节。"
        )
        self.log_panel.refresh()

    def _remove_completed_findings(self, report: CleanupExecutionReport) -> None:
        completed_ids = frozenset(
            result.finding_id
            for result in report.results
            if result.status is ExecutionStatus.COMPLETED
        )
        self.results_panel.remove_findings_by_id(completed_ids)

    def _handle_cleanup_error(self, message: str) -> None:
        self._cleanup_failed = True
        self.statusBar().showMessage(f"清理执行失败：{message}")

    def _finish_cleanup_ui(self) -> None:
        self.run_cleanup_button.setEnabled(True)
        self.start_scan_button.setEnabled(True)
        self.results_panel.progress_bar.setRange(0, 100)
        self.results_panel.progress_bar.setValue(0)
        self._cleanup_worker = None
        self._cleanup_thread = None

    def _uses_custom_cleanup_runner(self) -> bool:
        return self._use_custom_cleanup_runner


def build_main_window(store: JsonStrategyStore) -> MainWindow:
    """Load the strategy and create the main window wired to the store."""

    report = store.load_with_report()
    return MainWindow(
        report.strategy,
        save_strategy=store.save,
        initial_status="；".join(report.warnings) if report.warnings else None,
    )
