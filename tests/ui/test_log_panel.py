from __future__ import annotations

from datetime import UTC, datetime
from importlib import import_module
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QPushButton, QStackedWidget, QTableView, QWidget
from pytestqt.qtbot import QtBot

from cleanup_assistant.core.logging_store import JsonLinesLogStore
from cleanup_assistant.core.models import CleanupStrategy, RunLog, RunType, SafetyLevel
from cleanup_assistant.ui.main_window import MainWindow

pytestmark = pytest.mark.ui

NOW = datetime(2026, 6, 10, 11, 30, tzinfo=UTC)


def load_log_panel_class() -> Any:
    try:
        module = import_module("cleanup_assistant.ui.log_panel")
    except ModuleNotFoundError:
        pytest.fail("cleanup_assistant.ui.log_panel.LogPanel is not implemented for US4.")
    panel_class = getattr(module, "LogPanel", None)
    if panel_class is None:
        pytest.fail("LogPanel is not implemented for US4 log history workflow.")
    return panel_class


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


def append_fixture_logs(log_path: Path) -> JsonLinesLogStore:
    store = JsonLinesLogStore(log_path)
    store.append(
        RunLog(
            run_id="cleanup-1",
            run_type=RunType.CLEANUP,
            started_at=NOW,
            finished_at=NOW,
            strategy_summary={"enabled_categories": ("user_temp",)},
            totals={
                "status": {"completed": 2, "skipped": 1, "failed": 1},
                "bytes_freed": 4096,
            },
            events=(
                {
                    "event": "item_failed",
                    "finding_id": "locked-cache",
                    "status": "failed",
                    "message": "file is locked",
                    "error_code": "permission_denied",
                },
            ),
        )
    )
    return store


def table_text(panel: QWidget) -> str:
    table = panel.findChild(QTableView, "logHistoryTable")
    assert table is not None
    model = table.model()
    assert model is not None
    values: list[str] = []
    for row in range(model.rowCount()):
        for column in range(model.columnCount()):
            value = model.data(model.index(row, column), Qt.ItemDataRole.DisplayRole)
            if value is not None:
                values.append(str(value))
    return "\n".join(values)


def test_log_panel_displays_history_totals_failures_and_log_path(
    qtbot: QtBot,
    tmp_path: Path,
) -> None:
    log_path = tmp_path / "logs" / "runs.jsonl"
    store = append_fixture_logs(log_path)
    panel = load_log_panel_class()(store=store)
    qtbot.addWidget(panel)
    panel.show()

    summary = panel.findChild(QLabel, "logSummaryLabel")
    path_label = panel.findChild(QLabel, "logPathLabel")
    detail = panel.findChild(QLabel, "logDetailLabel")

    assert summary is not None
    assert path_label is not None
    assert detail is not None
    assert "完成 2" in summary.text()
    assert "失败 1" in summary.text()
    assert "4096" in summary.text()
    assert str(log_path) in path_label.text()
    assert "cleanup-1" in table_text(panel)
    assert "permission_denied" in detail.text()
    assert "file is locked" in detail.text()


def test_main_window_integrates_log_panel(qtbot: QtBot, tmp_path: Path) -> None:
    store = append_fixture_logs(tmp_path / "runs.jsonl")

    window = MainWindow(make_strategy(), log_store=store)
    qtbot.addWidget(window)

    log_nav = window.findChild(QPushButton, "logNavButton")
    page_stack = window.findChild(QStackedWidget, "mainPageStack")

    assert log_nav is not None
    assert page_stack is not None
    assert window.findChild(QTableView, "logHistoryTable") is not None
