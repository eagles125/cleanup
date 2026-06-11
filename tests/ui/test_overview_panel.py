from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QPushButton
from pytestqt.qtbot import QtBot

from cleanup_assistant.ui.overview_panel import OverviewPanel, OverviewSummary

pytestmark = pytest.mark.ui


def test_overview_panel_displays_dashboard_summary(qtbot: QtBot) -> None:
    panel = OverviewPanel()
    qtbot.addWidget(panel)

    panel.set_summary(
        OverviewSummary(
            total_count=324,
            selected_count=286,
            review_count=9,
            read_only_count=3,
            total_size_bytes=1_374_389_534,
            selected_size_bytes=1_202_590_720,
        )
    )
    panel.set_recent_log_text("最近记录：清理完成，释放 860 MB。")

    total_size = panel.findChild(QLabel, "overviewTotalSizeLabel")
    selected_count = panel.findChild(QLabel, "overviewSelectedCountLabel")
    review_count = panel.findChild(QLabel, "overviewReviewCountLabel")
    recent_log = panel.findChild(QLabel, "overviewRecentLogLabel")

    assert total_size is not None
    assert selected_count is not None
    assert review_count is not None
    assert recent_log is not None
    assert "1.3 GB" in total_size.text()
    assert selected_count.text() == "286"
    assert review_count.text() == "9"
    assert "释放 860 MB" in recent_log.text()


def test_overview_panel_emits_primary_action_signals(qtbot: QtBot) -> None:
    panel = OverviewPanel()
    qtbot.addWidget(panel)
    start_events: list[bool] = []
    cleanup_events: list[bool] = []
    panel.start_scan_requested.connect(lambda: start_events.append(True))
    panel.review_results_requested.connect(lambda: cleanup_events.append(True))

    start_button = panel.findChild(QPushButton, "overviewStartScanButton")
    cleanup_button = panel.findChild(QPushButton, "overviewReviewResultsButton")

    assert start_button is not None
    assert cleanup_button is not None

    qtbot.mouseClick(start_button, Qt.MouseButton.LeftButton)
    qtbot.mouseClick(cleanup_button, Qt.MouseButton.LeftButton)

    assert start_events == [True]
    assert cleanup_events == [True]
    assert cleanup_button.text() == "查看结果并清理"
