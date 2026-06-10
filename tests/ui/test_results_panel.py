from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from importlib import import_module
from typing import cast

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QLineEdit, QProgressBar, QPushButton, QTableView, QWidget
from pytestqt.qtbot import QtBot

from cleanup_assistant.core.models import CleanupFinding, FindingKind, SafetyLevel

pytestmark = pytest.mark.ui

NOW = datetime(2026, 6, 9, 12, 0, tzinfo=UTC)


def load_results_panel_class() -> type[QWidget]:
    try:
        module = import_module("cleanup_assistant.ui.results_panel")
    except ModuleNotFoundError:
        pytest.fail("cleanup_assistant.ui.results_panel.ResultsPanel is not implemented for US2.")
    panel_class = getattr(module, "ResultsPanel", None)
    if panel_class is None:
        pytest.fail("ResultsPanel is not implemented for US2 result review workflow.")
    return cast(type[QWidget], panel_class)


def make_finding(
    finding_id: str,
    *,
    category_id: str = "windows_temp",
    safety: SafetyLevel = SafetyLevel.SAFE,
    kind: FindingKind = FindingKind.FILE,
    selected_by_default: bool = False,
) -> CleanupFinding:
    return CleanupFinding(
        id=finding_id,
        category_id=category_id,
        kind=kind,
        display_name=finding_id,
        location=(
            r"HKCU\Software\StaleApp"
            if kind is FindingKind.REGISTRY_KEY
            else rf"C:\Windows\Temp\{finding_id}.tmp"
        ),
        estimated_size_bytes=None if kind is FindingKind.REGISTRY_KEY else 256,
        safety=safety,
        recommendation="Review before cleanup.",
        evidence=("Results panel fixture.",),
        selected_by_default=selected_by_default,
        requires_elevation=False,
        last_modified=NOW - timedelta(hours=48),
    )


def sample_findings() -> tuple[CleanupFinding, ...]:
    return (
        make_finding("safe-temp", selected_by_default=True),
        make_finding("review-cache", category_id="browser_cache", safety=SafetyLevel.REVIEW),
        make_finding(
            "recycle-bin-item",
            category_id="recycle_bin",
            kind=FindingKind.RECYCLE_BIN_ITEM,
            safety=SafetyLevel.CAUTION,
            selected_by_default=True,
        ),
        make_finding(
            "registry-key",
            category_id="registry",
            kind=FindingKind.REGISTRY_KEY,
            safety=SafetyLevel.READ_ONLY,
        ),
    )


def build_panel(qtbot: QtBot) -> QWidget:
    panel = load_results_panel_class()()
    qtbot.addWidget(panel)
    set_findings = getattr(panel, "set_findings", None)
    if not callable(set_findings):
        pytest.fail("ResultsPanel.set_findings(tuple[CleanupFinding, ...]) is required.")
    cast(Callable[[tuple[CleanupFinding, ...]], None], set_findings)(sample_findings())
    panel.show()
    return panel


def selected_finding_ids(panel: QWidget) -> tuple[str, ...]:
    selected_findings = getattr(panel, "selected_findings", None)
    if not callable(selected_findings):
        pytest.fail("ResultsPanel.selected_findings() is required for cleanup planning.")
    findings = cast(tuple[CleanupFinding, ...], selected_findings())
    return tuple(finding.id for finding in findings)


def table_text(panel: QWidget) -> str:
    table = panel.findChild(QTableView, "resultsTable")
    assert table is not None
    model = table.model()
    assert model is not None
    cells: list[str] = []
    for row in range(model.rowCount()):
        for column in range(model.columnCount()):
            value = model.data(model.index(row, column), Qt.ItemDataRole.DisplayRole)
            if value is not None:
                cells.append(str(value))
    return "\n".join(cells)


def test_results_panel_displays_category_counts_and_safety_markers(qtbot: QtBot) -> None:
    panel = build_panel(qtbot)

    table = panel.findChild(QTableView, "resultsTable")
    windows_count = panel.findChild(QLabel, "categoryCountLabel_windows_temp")
    registry_count = panel.findChild(QLabel, "categoryCountLabel_registry")
    read_only_badge = panel.findChild(QLabel, "readOnlyBadge_registry-key")
    review_badge = panel.findChild(QLabel, "riskBadge_review-cache")

    assert table is not None
    assert windows_count is not None
    assert registry_count is not None
    assert read_only_badge is not None
    assert review_badge is not None
    assert "1" in windows_count.text()
    assert "1" in registry_count.text()
    assert read_only_badge.isVisible() is True
    assert review_badge.isVisible() is True


def test_results_panel_exposes_finding_details_and_scan_controls(qtbot: QtBot) -> None:
    panel = build_panel(qtbot)
    details = panel.findChild(QLabel, "findingDetailsLabel")
    progress = panel.findChild(QProgressBar, "scanProgressBar")
    cancel_scan = panel.findChild(QPushButton, "cancelScanButton")
    text = table_text(panel)

    assert details is not None
    assert progress is not None
    assert cancel_scan is not None
    assert "C:\\Windows\\Temp\\safe-temp.tmp" in text
    assert "256" in text
    assert "Review before cleanup." in details.text()
    assert "Results panel fixture." in details.text()


def test_results_panel_filters_by_search_text(qtbot: QtBot) -> None:
    panel = build_panel(qtbot)
    search = panel.findChild(QLineEdit, "resultsSearchLineEdit")

    assert search is not None

    search.setText("registry")

    text = table_text(panel)
    assert "registry-key" in text
    assert "safe-temp" not in text
    assert "review-cache" not in text


def test_results_panel_selects_and_clears_cleanable_findings(qtbot: QtBot) -> None:
    panel = build_panel(qtbot)
    select_all = panel.findChild(QPushButton, "selectAllResultsButton")
    clear_selection = panel.findChild(QPushButton, "clearResultsSelectionButton")
    selection_summary = panel.findChild(QLabel, "selectionSummaryLabel")

    assert select_all is not None
    assert clear_selection is not None
    assert selection_summary is not None
    assert selected_finding_ids(panel) == ("safe-temp", "recycle-bin-item")
    assert selection_summary.text() == "已选 2 项"

    qtbot.mouseClick(select_all, Qt.MouseButton.LeftButton)

    assert selected_finding_ids(panel) == ("safe-temp", "review-cache", "recycle-bin-item")
    assert selection_summary.text() == "已选 3 项"

    qtbot.mouseClick(clear_selection, Qt.MouseButton.LeftButton)

    assert selected_finding_ids(panel) == ()
    assert selection_summary.text() == "已选 0 项"


def test_results_panel_shows_and_updates_row_check_states(qtbot: QtBot) -> None:
    panel = build_panel(qtbot)
    table = panel.findChild(QTableView, "resultsTable")
    select_all = panel.findChild(QPushButton, "selectAllResultsButton")
    clear_selection = panel.findChild(QPushButton, "clearResultsSelectionButton")

    assert table is not None
    assert select_all is not None
    assert clear_selection is not None
    model = table.model()
    assert model is not None

    safe_index = model.index(0, 0)
    review_index = model.index(1, 0)
    registry_index = model.index(3, 0)

    assert model.headerData(0, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole) == "选择"
    assert model.data(safe_index, Qt.ItemDataRole.CheckStateRole) == Qt.CheckState.Checked
    assert model.data(review_index, Qt.ItemDataRole.CheckStateRole) == Qt.CheckState.Unchecked
    assert model.data(registry_index, Qt.ItemDataRole.CheckStateRole) is None

    qtbot.mouseClick(select_all, Qt.MouseButton.LeftButton)

    assert model.data(review_index, Qt.ItemDataRole.CheckStateRole) == Qt.CheckState.Checked

    qtbot.mouseClick(clear_selection, Qt.MouseButton.LeftButton)

    assert model.data(safe_index, Qt.ItemDataRole.CheckStateRole) == Qt.CheckState.Unchecked
    assert model.data(review_index, Qt.ItemDataRole.CheckStateRole) == Qt.CheckState.Unchecked


def test_results_panel_allows_individual_row_selection(qtbot: QtBot) -> None:
    panel = build_panel(qtbot)
    table = panel.findChild(QTableView, "resultsTable")
    selection_summary = panel.findChild(QLabel, "selectionSummaryLabel")

    assert table is not None
    assert selection_summary is not None
    model = table.model()
    assert model is not None

    review_index = model.index(1, 0)
    registry_index = model.index(3, 0)

    assert model.setData(review_index, Qt.CheckState.Checked, Qt.ItemDataRole.CheckStateRole)
    assert "review-cache" in selected_finding_ids(panel)
    assert selection_summary.text() == "已选 3 项"

    assert not model.setData(registry_index, Qt.CheckState.Checked, Qt.ItemDataRole.CheckStateRole)
    assert "registry-key" not in selected_finding_ids(panel)
    assert selection_summary.text() == "已选 3 项"


def test_results_panel_prevents_read_only_finding_selection(qtbot: QtBot) -> None:
    panel = build_panel(qtbot)
    select_all = panel.findChild(QPushButton, "selectAllResultsButton")

    assert select_all is not None

    qtbot.mouseClick(select_all, Qt.MouseButton.LeftButton)

    assert "registry-key" not in selected_finding_ids(panel)
