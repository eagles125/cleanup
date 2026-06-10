from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from importlib import import_module
from typing import cast

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QTableView,
    QTreeView,
    QWidget,
)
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


def tree_text(panel: QWidget) -> str:
    tree = panel.findChild(QTreeView, "resultsTree")
    assert tree is not None
    model = tree.model()
    assert model is not None
    cells: list[str] = []
    for row in range(model.rowCount()):
        category_index = model.index(row, 0)
        cells.append(str(model.data(category_index, Qt.ItemDataRole.DisplayRole)))
        for child_row in range(model.rowCount(category_index)):
            child_index = model.index(child_row, 0, category_index)
            cells.append(str(model.data(child_index, Qt.ItemDataRole.DisplayRole)))
    return "\n".join(cells)


def table_rows(table: QTableView) -> list[list[str]]:
    model = table.model()
    assert model is not None
    rows: list[list[str]] = []
    for row in range(model.rowCount()):
        rows.append(
            [
                str(model.data(model.index(row, column), Qt.ItemDataRole.DisplayRole))
                for column in range(model.columnCount())
            ]
        )
    return rows


def test_results_panel_displays_tree_and_summary_tables(qtbot: QtBot) -> None:
    panel = build_panel(qtbot)

    tree = panel.findChild(QTreeView, "resultsTree")
    scan_summary = panel.findChild(QTableView, "scanSummaryTable")
    selected_summary = panel.findChild(QTableView, "selectedSummaryTable")
    selection_summary = panel.findChild(QLabel, "selectionSummaryLabel")

    assert tree is not None
    assert scan_summary is not None
    assert selected_summary is not None
    assert selection_summary is not None
    assert "Windows 临时文件" in tree_text(panel)
    assert "注册表扫描" in tree_text(panel)
    assert ["Windows 临时文件", "1", "0", "0", "1", "256 B"] in table_rows(scan_summary)
    assert ["注册表扫描", "0", "0", "1", "1", "0 B"] in table_rows(scan_summary)
    assert ["Windows 临时文件", "1", "0", "1", "256 B"] in table_rows(selected_summary)
    assert selection_summary.text() == "匹配 4 / 总计 4，已选 2 项，预计释放 512 B"


def test_results_panel_exposes_finding_details_and_scan_controls(qtbot: QtBot) -> None:
    panel = build_panel(qtbot)
    details = panel.findChild(QLabel, "findingDetailsLabel")
    progress = panel.findChild(QProgressBar, "scanProgressBar")
    cancel_scan = panel.findChild(QPushButton, "cancelScanButton")
    text = tree_text(panel)

    assert details is not None
    assert progress is not None
    assert cancel_scan is not None
    assert "C:\\Windows\\Temp\\safe-temp.tmp" in text
    assert "Review before cleanup." in details.text()
    assert "Results panel fixture." in details.text()


def test_results_panel_filters_by_multi_keyword_search(qtbot: QtBot) -> None:
    panel = build_panel(qtbot)
    search = panel.findChild(QLineEdit, "resultsSearchLineEdit")
    selection_summary = panel.findChild(QLabel, "selectionSummaryLabel")

    assert search is not None
    assert selection_summary is not None

    search.setText("注册表 read_only")

    text = tree_text(panel)
    assert "registry-key" in text
    assert "safe-temp" not in text
    assert "review-cache" not in text
    assert selection_summary.text() == "匹配 1 / 总计 4，已选 2 项，预计释放 512 B"


def test_results_panel_selects_and_clears_cleanable_findings(qtbot: QtBot) -> None:
    panel = build_panel(qtbot)
    select_all = panel.findChild(QPushButton, "selectAllResultsButton")
    clear_selection = panel.findChild(QPushButton, "clearResultsSelectionButton")
    selection_summary = panel.findChild(QLabel, "selectionSummaryLabel")

    assert select_all is not None
    assert clear_selection is not None
    assert selection_summary is not None
    assert selected_finding_ids(panel) == ("safe-temp", "recycle-bin-item")

    qtbot.mouseClick(select_all, Qt.MouseButton.LeftButton)

    assert selected_finding_ids(panel) == ("safe-temp", "review-cache", "recycle-bin-item")
    assert selection_summary.text() == "匹配 4 / 总计 4，已选 3 项，预计释放 768 B"

    qtbot.mouseClick(clear_selection, Qt.MouseButton.LeftButton)

    assert selected_finding_ids(panel) == ()
    assert selection_summary.text() == "匹配 4 / 总计 4，已选 0 项，预计释放 0 B"


def test_results_panel_allows_individual_tree_selection(qtbot: QtBot) -> None:
    panel = build_panel(qtbot)
    tree = panel.findChild(QTreeView, "resultsTree")
    selection_summary = panel.findChild(QLabel, "selectionSummaryLabel")

    assert tree is not None
    assert selection_summary is not None
    model = tree.model()
    assert model is not None

    browser_category = model.index(1, 0)
    browser_child = model.index(0, 0, browser_category)
    registry_category = model.index(3, 0)
    registry_child = model.index(0, 0, registry_category)

    assert model.setData(browser_child, Qt.CheckState.Checked, Qt.ItemDataRole.CheckStateRole)
    assert "review-cache" in selected_finding_ids(panel)
    assert selection_summary.text() == "匹配 4 / 总计 4，已选 3 项，预计释放 768 B"

    assert not model.setData(registry_child, Qt.CheckState.Checked, Qt.ItemDataRole.CheckStateRole)
    assert "registry-key" not in selected_finding_ids(panel)


def test_results_panel_toggles_selection_when_tree_rows_are_clicked(qtbot: QtBot) -> None:
    panel = build_panel(qtbot)
    tree = panel.findChild(QTreeView, "resultsTree")
    selection_summary = panel.findChild(QLabel, "selectionSummaryLabel")

    assert tree is not None
    assert selection_summary is not None
    model = tree.model()
    assert model is not None

    browser_category = model.index(1, 0)
    browser_child = model.index(0, 0, browser_category)
    registry_category = model.index(3, 0)
    registry_child = model.index(0, 0, registry_category)

    tree.expandAll()

    right_side_click = tree.visualRect(browser_child).center()
    right_side_click.setX(tree.viewport().width() - 8)

    qtbot.mouseClick(
        tree.viewport(),
        Qt.MouseButton.LeftButton,
        pos=right_side_click,
    )

    assert "review-cache" in selected_finding_ids(panel)
    assert selection_summary.text() == "匹配 4 / 总计 4，已选 3 项，预计释放 768 B"

    qtbot.mouseClick(
        tree.viewport(),
        Qt.MouseButton.LeftButton,
        pos=tree.visualRect(browser_child).center(),
    )

    assert "review-cache" not in selected_finding_ids(panel)

    qtbot.mouseClick(
        tree.viewport(),
        Qt.MouseButton.LeftButton,
        pos=tree.visualRect(browser_category).center(),
    )

    assert "review-cache" in selected_finding_ids(panel)

    qtbot.mouseClick(
        tree.viewport(),
        Qt.MouseButton.LeftButton,
        pos=tree.visualRect(registry_child).center(),
    )

    assert "registry-key" not in selected_finding_ids(panel)


def test_results_panel_expander_click_does_not_toggle_category_selection(qtbot: QtBot) -> None:
    panel = build_panel(qtbot)
    tree = panel.findChild(QTreeView, "resultsTree")

    assert tree is not None
    model = tree.model()
    assert model is not None

    windows_category = model.index(0, 0)
    assert tree.isExpanded(windows_category)
    assert "safe-temp" in selected_finding_ids(panel)

    expander_click = tree.visualRect(windows_category).center()
    expander_click.setX(4)

    qtbot.mouseClick(
        tree.viewport(),
        Qt.MouseButton.LeftButton,
        pos=expander_click,
    )

    assert not tree.isExpanded(windows_category)
    assert "safe-temp" in selected_finding_ids(panel)


def test_results_panel_prevents_read_only_finding_selection(qtbot: QtBot) -> None:
    panel = build_panel(qtbot)
    select_all = panel.findChild(QPushButton, "selectAllResultsButton")

    assert select_all is not None

    qtbot.mouseClick(select_all, Qt.MouseButton.LeftButton)

    assert "registry-key" not in selected_finding_ids(panel)
