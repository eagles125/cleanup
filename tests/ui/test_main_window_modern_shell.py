from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QPushButton, QStackedWidget, QTableView
from pytestqt.qtbot import QtBot

from cleanup_assistant.core.models import CleanupStrategy, SafetyLevel
from cleanup_assistant.ui.main_window import MainWindow

pytestmark = pytest.mark.ui


def default_strategy() -> CleanupStrategy:
    return CleanupStrategy(
        version=1,
        enabled_categories=frozenset({"user_temp", "registry"}),
        default_selected_categories=frozenset({"user_temp"}),
        maximum_default_safety=SafetyLevel.CAUTION,
        skip_recent_hours=10,
        preview_only=False,
        include_third_party=True,
        include_registry_scan=True,
    )


def test_main_window_uses_modern_left_navigation_shell(qtbot: QtBot) -> None:
    window = MainWindow(default_strategy())
    qtbot.addWidget(window)

    page_stack = window.findChild(QStackedWidget, "mainPageStack")
    overview_nav = window.findChild(QPushButton, "overviewNavButton")
    results_nav = window.findChild(QPushButton, "resultsNavButton")
    strategy_nav = window.findChild(QPushButton, "strategyNavButton")
    log_nav = window.findChild(QPushButton, "logNavButton")
    overview_title = window.findChild(QLabel, "overviewTitleLabel")

    assert page_stack is not None
    assert overview_nav is not None
    assert results_nav is not None
    assert strategy_nav is not None
    assert log_nav is not None
    assert overview_title is not None
    assert window.findChild(QStackedWidget, "mainPageStack") is window.page_stack
    assert page_stack.currentWidget() is window.overview_panel
    assert overview_nav.isChecked() is True
    assert overview_title.text() == "概览"


def test_main_window_navigation_switches_existing_pages(qtbot: QtBot) -> None:
    window = MainWindow(default_strategy())
    qtbot.addWidget(window)

    page_stack = window.findChild(QStackedWidget, "mainPageStack")
    results_nav = window.findChild(QPushButton, "resultsNavButton")
    strategy_nav = window.findChild(QPushButton, "strategyNavButton")
    log_nav = window.findChild(QPushButton, "logNavButton")

    assert page_stack is not None
    assert results_nav is not None
    assert strategy_nav is not None
    assert log_nav is not None

    qtbot.mouseClick(results_nav, Qt.MouseButton.LeftButton)
    assert page_stack.currentWidget() is window.scan_page

    qtbot.mouseClick(strategy_nav, Qt.MouseButton.LeftButton)
    assert page_stack.currentWidget() is window.strategy_panel

    qtbot.mouseClick(log_nav, Qt.MouseButton.LeftButton)
    assert page_stack.currentWidget() is window.log_panel
    assert window.findChild(QTableView, "logHistoryTable") is not None


def test_overview_primary_actions_reuse_scan_and_cleanup_buttons(qtbot: QtBot) -> None:
    window = MainWindow(default_strategy())
    qtbot.addWidget(window)

    overview_scan = window.findChild(QPushButton, "overviewStartScanButton")
    overview_cleanup = window.findChild(QPushButton, "overviewRunCleanupButton")
    start_scan = window.findChild(QPushButton, "startScanButton")
    run_cleanup = window.findChild(QPushButton, "runCleanupButton")

    assert overview_scan is not None
    assert overview_cleanup is not None
    assert start_scan is not None
    assert run_cleanup is not None
    assert overview_scan.text() == "开始扫描"
    assert overview_cleanup.text() == "执行清理"
