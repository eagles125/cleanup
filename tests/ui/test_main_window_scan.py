from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QPushButton
from pytestqt.qtbot import QtBot

from cleanup_assistant.core.models import CleanupFinding, CleanupStrategy, FindingKind, SafetyLevel
from cleanup_assistant.ui.main_window import MainWindow

pytestmark = pytest.mark.ui


def default_strategy() -> CleanupStrategy:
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


def finding() -> CleanupFinding:
    return CleanupFinding(
        id="user-temp-1",
        category_id="user_temp",
        kind=FindingKind.FILE,
        display_name="cache.tmp",
        location=r"C:\Users\Ada\AppData\Local\Temp\cache.tmp",
        estimated_size_bytes=64,
        safety=SafetyLevel.SAFE,
        recommendation="Review before cleanup.",
        evidence=("Main window scan fixture.",),
        selected_by_default=True,
        requires_elevation=False,
    )


class FakeScanWorker:
    def __init__(self, batch: tuple[CleanupFinding, ...]) -> None:
        self.batch = batch
        self.cancelled = False
        self.scan_calls = 0

    def run(self) -> None:
        raise AssertionError("MainWindow should not synchronously run the worker twice")

    def cancel(self) -> None:
        self.cancelled = True

    def scan_batches(self) -> tuple[tuple[CleanupFinding, ...], ...]:
        self.scan_calls += 1
        return (self.batch,)


class FailingScanWorker:
    def __init__(self) -> None:
        self.cancelled = False

    def cancel(self) -> None:
        self.cancelled = True

    def scan_batches(self) -> tuple[tuple[CleanupFinding, ...], ...]:
        raise RuntimeError("fixture failure")


def test_main_window_scan_action_streams_results_and_cancel_signal(qtbot: QtBot) -> None:
    worker = FakeScanWorker((finding(),))

    def worker_factory(_strategy: CleanupStrategy) -> FakeScanWorker:
        return worker

    window = MainWindow(default_strategy(), scan_worker_factory=worker_factory)
    qtbot.addWidget(window)

    start_scan = window.findChild(QPushButton, "startScanButton")
    cancel_scan = window.findChild(QPushButton, "cancelScanButton")

    assert start_scan is not None
    assert cancel_scan is not None

    qtbot.mouseClick(start_scan, Qt.MouseButton.LeftButton)

    assert worker.scan_calls == 1
    assert tuple(item.id for item in window.results_panel.selected_findings()) == ("user-temp-1",)

    qtbot.mouseClick(cancel_scan, Qt.MouseButton.LeftButton)

    assert worker.cancelled is True


def test_main_window_preserves_scan_error_status(qtbot: QtBot) -> None:
    worker = FailingScanWorker()

    def worker_factory(_strategy: CleanupStrategy) -> FailingScanWorker:
        return worker

    window = MainWindow(default_strategy(), scan_worker_factory=worker_factory)
    qtbot.addWidget(window)

    start_scan = window.findChild(QPushButton, "startScanButton")

    assert start_scan is not None

    qtbot.mouseClick(start_scan, Qt.MouseButton.LeftButton)

    assert "发生错误" in window.statusBar().currentMessage()
