from __future__ import annotations

import pytest
from PySide6.QtCore import Qt

from cleanup_assistant.ui.results_models import CategorySummary, SummaryTableModel

pytestmark = pytest.mark.ui


def summaries() -> tuple[CategorySummary, ...]:
    return (
        CategorySummary(
            category_id="user_temp",
            label="用户临时文件",
            file_count=2,
            directory_count=1,
            read_only_count=0,
            total_count=3,
            total_size_bytes=1536,
            selected_file_count=1,
            selected_directory_count=1,
            selected_total_count=2,
            selected_size_bytes=1024,
        ),
        CategorySummary(
            category_id="registry",
            label="注册表扫描",
            read_only_count=2,
            total_count=2,
            total_size_bytes=0,
        ),
    )


def table_rows(model: SummaryTableModel) -> list[list[str]]:
    rows: list[list[str]] = []
    for row in range(model.rowCount()):
        rows.append(
            [
                str(model.data(model.index(row, column), Qt.ItemDataRole.DisplayRole))
                for column in range(model.columnCount())
            ]
        )
    return rows


def headers(model: SummaryTableModel) -> list[str]:
    return [
        str(model.headerData(column, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole))
        for column in range(model.columnCount())
    ]


def test_scan_summary_table_model_displays_per_category_counts_and_size() -> None:
    model = SummaryTableModel(mode="scan")
    model.set_summaries(summaries())

    assert headers(model) == ["分类", "文件个数", "目录个数", "只读项数", "总项数", "预计大小"]
    assert table_rows(model) == [
        ["用户临时文件", "2", "1", "0", "3", "1.5 KB"],
        ["注册表扫描", "0", "0", "2", "2", "0 B"],
    ]


def test_selected_summary_table_model_displays_selected_counts_and_release_size() -> None:
    model = SummaryTableModel(mode="selected")
    model.set_summaries(summaries())

    assert headers(model) == [
        "分类",
        "已选文件个数",
        "已选目录个数",
        "已选总项数",
        "已选预计释放大小",
    ]
    assert table_rows(model) == [
        ["用户临时文件", "1", "1", "2", "1 KB"],
        ["注册表扫描", "0", "0", "0", "0 B"],
    ]
