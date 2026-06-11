"""Main application window for the cleanup assistant."""

from __future__ import annotations

import ctypes
import os
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from typing import Protocol

from PySide6.QtCore import QEvent, QPoint, Qt, QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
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
from cleanup_assistant.ui.overview_panel import OverviewPanel, OverviewSummary
from cleanup_assistant.ui.results_panel import ResultsPanel
from cleanup_assistant.ui.strategy_panel import StrategyPanel
from cleanup_assistant.ui.theme import modern_theme_qss
from cleanup_assistant.ui.window_chrome import (
    HTCLIENT,
    WM_NCHITTEST,
    WindowTitleBar,
    hit_test_resize_border,
)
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

RESIZE_BORDER_MARGIN = 8


class _NativeMessage(ctypes.Structure):
    _fields_ = (
        ("hwnd", ctypes.c_void_p),
        ("message", ctypes.c_uint),
        ("wParam", ctypes.c_size_t),
        ("lParam", ctypes.c_ssize_t),
        ("time", ctypes.c_uint),
        ("pt_x", ctypes.c_long),
        ("pt_y", ctypes.c_long),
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
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet(modern_theme_qss())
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

        self.strategy_panel = StrategyPanel(strategy)
        self.strategy_panel.save_button.clicked.connect(self.save_strategy)
        self.results_panel = ResultsPanel()
        self.results_panel.summary_changed.connect(self._refresh_overview_summary)
        self.start_scan_button = QPushButton("开始扫描")
        self.start_scan_button.setObjectName("startScanButton")
        self.start_scan_button.clicked.connect(self.start_scan)
        self.run_cleanup_button = QPushButton("执行清理")
        self.run_cleanup_button.setObjectName("runCleanupButton")
        self.run_cleanup_button.clicked.connect(self.run_cleanup)
        self.results_panel.cancel_scan_button.clicked.connect(self.cancel_scan)
        self.scan_page = self._build_scan_page()
        self.log_panel = LogPanel(store=self._log_store)
        self.overview_panel = OverviewPanel()
        self.overview_panel.start_scan_requested.connect(self.start_scan)
        self.overview_panel.review_results_requested.connect(self._show_scan_page)
        self.title_bar = WindowTitleBar("Windows 清理助手")
        self.title_bar.minimize_requested.connect(self.showMinimized)
        self.title_bar.maximize_restore_requested.connect(self._toggle_maximized)
        self.title_bar.close_requested.connect(self.close)

        self.page_stack = QStackedWidget()
        self.page_stack.setObjectName("mainPageStack")
        self.page_stack.addWidget(self.overview_panel)
        self.page_stack.addWidget(self.scan_page)
        self.page_stack.addWidget(self.strategy_panel)
        self.page_stack.addWidget(self.log_panel)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        self.overview_nav_button = self._create_nav_button("概览", "overviewNavButton")
        self.results_nav_button = self._create_nav_button("扫描清理", "resultsNavButton")
        self.strategy_nav_button = self._create_nav_button("策略", "strategyNavButton")
        self.log_nav_button = self._create_nav_button("日志", "logNavButton")
        self._connect_navigation()
        self.setCentralWidget(self._build_modern_shell())
        self.overview_nav_button.setChecked(True)
        self.page_stack.setCurrentWidget(self.overview_panel)
        self._refresh_overview_summary()
        self._refresh_overview_log()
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
        self._refresh_sidebar_status()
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
            self._refresh_overview_log()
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
        self._refresh_overview_log()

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

    def _build_modern_shell(self) -> QWidget:
        root = QWidget()
        root.setObjectName("modernRoot")
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(12, 12, 12, 12)
        root_layout.setSpacing(0)

        frame = QFrame()
        frame.setObjectName("modernWindowFrame")
        shadow = QGraphicsDropShadowEffect(frame)
        shadow.setBlurRadius(28)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(15, 23, 42, 70))
        frame.setGraphicsEffect(shadow)

        frame_layout = QVBoxLayout(frame)
        frame_layout.setContentsMargins(0, 0, 0, 0)
        frame_layout.setSpacing(0)
        frame_layout.addWidget(self.title_bar)

        body = QWidget()
        body.setObjectName("modernBody")
        body_layout = QHBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)
        body_layout.addWidget(self._build_sidebar())

        content = QWidget()
        content.setObjectName("modernContent")
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(22, 20, 22, 20)
        content_layout.addWidget(self.page_stack)
        body_layout.addWidget(content, 1)
        frame_layout.addWidget(body, 1)
        root_layout.addWidget(frame)
        return root

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("modernSidebar")
        sidebar.setFixedWidth(210)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(18, 20, 18, 18)
        layout.setSpacing(12)

        brand = QLabel("Windows 清理助手")
        brand.setObjectName("brandTitleLabel")
        layout.addWidget(brand)
        layout.addSpacing(8)
        layout.addWidget(self.overview_nav_button)
        layout.addWidget(self.results_nav_button)
        layout.addWidget(self.strategy_nav_button)
        layout.addWidget(self.log_nav_button)
        layout.addStretch(1)

        self.sidebar_status_label = QLabel()
        self.sidebar_status_label.setObjectName("sidebarStatusLabel")
        self.sidebar_status_label.setWordWrap(True)
        layout.addWidget(self.sidebar_status_label)
        self._refresh_sidebar_status()
        return sidebar

    def _create_nav_button(self, text: str, object_name: str) -> QPushButton:
        button = QPushButton(text)
        button.setObjectName(object_name)
        button.setCheckable(True)
        self._nav_group.addButton(button)
        return button

    def _connect_navigation(self) -> None:
        self.overview_nav_button.clicked.connect(self._show_overview_page)
        self.results_nav_button.clicked.connect(self._show_scan_page)
        self.strategy_nav_button.clicked.connect(
            lambda: self.page_stack.setCurrentWidget(self.strategy_panel)
        )
        self.log_nav_button.clicked.connect(
            lambda: self.page_stack.setCurrentWidget(self.log_panel)
        )

    def _show_overview_page(self) -> None:
        self.overview_nav_button.setChecked(True)
        self.page_stack.setCurrentWidget(self.overview_panel)

    def _show_scan_page(self) -> None:
        self.results_nav_button.setChecked(True)
        self.page_stack.setCurrentWidget(self.scan_page)

    def _refresh_sidebar_status(self) -> None:
        strategy = self.strategy_panel.strategy()
        preview_text = "仅预览" if strategy.preview_only else "可执行清理"
        self.sidebar_status_label.setText(
            f"安全模式：{preview_text}\n"
            f"注册表：{'只读扫描' if strategy.include_registry_scan else '不扫描'}\n"
            f"最近文件保护：{strategy.skip_recent_hours} 小时"
        )

    def _refresh_overview_summary(self) -> None:
        summary = self.results_panel.summary()
        self.overview_panel.set_summary(
            OverviewSummary(
                total_count=summary.total_count,
                selected_count=summary.selected_count,
                review_count=summary.review_count,
                read_only_count=summary.read_only_count,
                total_size_bytes=summary.total_size_bytes,
                selected_size_bytes=summary.selected_size_bytes,
            )
        )

    def _refresh_overview_log(self) -> None:
        summaries = self._log_store.latest_summaries(limit=1)
        if not summaries:
            self.overview_panel.set_recent_log_text("暂无日志。")
            return
        latest = summaries[0]
        self.overview_panel.set_recent_log_text(
            f"最近 {latest.run_type.value}：完成 {latest.completed_count}，"
            f"跳过 {latest.skipped_count}，失败 {latest.failed_count}，"
            f"释放 {latest.bytes_freed} 字节。"
        )

    def _toggle_maximized(self) -> None:
        if self.isMaximized():
            self.showNormal()
            self.title_bar.set_maximized(False)
            return
        self.showMaximized()
        self.title_bar.set_maximized(True)

    def changeEvent(self, event: QEvent) -> None:  # noqa: N802
        if event.type() == QEvent.Type.WindowStateChange:
            self.title_bar.set_maximized(self.isMaximized())
        super().changeEvent(event)

    def nativeEvent(self, event_type: bytes | str, message: int) -> tuple[bool, int]:  # noqa: N802
        if event_type not in (b"windows_generic_MSG", "windows_generic_MSG"):
            return super().nativeEvent(event_type, message)
        native_message = _NativeMessage.from_address(int(message))
        if native_message.message != WM_NCHITTEST or self.isMaximized():
            return super().nativeEvent(event_type, message)

        x = _signed_low_word(native_message.lParam)
        y = _signed_high_word(native_message.lParam)
        local = self.mapFromGlobal(QPoint(x, y))
        hit = hit_test_resize_border(
            local.x(),
            local.y(),
            self.width(),
            self.height(),
            RESIZE_BORDER_MARGIN,
        )
        if hit == HTCLIENT:
            return super().nativeEvent(event_type, message)
        return True, hit


def build_main_window(store: JsonStrategyStore) -> MainWindow:
    """Load the strategy and create the main window wired to the store."""

    report = store.load_with_report()
    return MainWindow(
        report.strategy,
        save_strategy=store.save,
        initial_status="；".join(report.warnings) if report.warnings else None,
    )


def _signed_low_word(value: int) -> int:
    word = value & 0xFFFF
    return word - 0x10000 if word & 0x8000 else word


def _signed_high_word(value: int) -> int:
    word = (value >> 16) & 0xFFFF
    return word - 0x10000 if word & 0x8000 else word
