from __future__ import annotations

from datetime import UTC, datetime

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QSignalSpy

from cleanup_assistant.core.models import CleanupFinding, FindingKind, SafetyLevel
from cleanup_assistant.ui.results_models import ResultsTreeModel

pytestmark = pytest.mark.ui

NOW = datetime(2026, 6, 10, 12, 0, tzinfo=UTC)


def finding(
    finding_id: str,
    *,
    category_id: str = "user_temp",
    kind: FindingKind = FindingKind.FILE,
    safety: SafetyLevel = SafetyLevel.SAFE,
    selected_by_default: bool = False,
) -> CleanupFinding:
    return CleanupFinding(
        id=finding_id,
        category_id=category_id,
        kind=kind,
        display_name=finding_id,
        location=rf"C:\Fixture\{finding_id}",
        estimated_size_bytes=256,
        safety=safety,
        recommendation="Review before cleanup.",
        evidence=("Tree model fixture.",),
        selected_by_default=selected_by_default,
        requires_elevation=False,
        last_modified=NOW,
    )


def sample_findings() -> tuple[CleanupFinding, ...]:
    return (
        finding("temp-safe", selected_by_default=True),
        finding("temp-review", safety=SafetyLevel.REVIEW),
        finding("browser-cache", category_id="browser_cache"),
        finding(
            "registry-key",
            category_id="registry",
            kind=FindingKind.REGISTRY_KEY,
            safety=SafetyLevel.READ_ONLY,
        ),
    )


def test_results_tree_model_groups_findings_by_category() -> None:
    model = ResultsTreeModel()
    model.set_findings(sample_findings())

    assert model.rowCount() == 3
    first_category = model.index(0, 0)
    assert "用户临时文件" in str(model.data(first_category, Qt.ItemDataRole.DisplayRole))
    assert "2 项" in str(model.data(first_category, Qt.ItemDataRole.DisplayRole))
    assert model.rowCount(first_category) == 2

    first_child = model.index(0, 0, first_category)
    assert model.finding_for_index(first_child).id == "temp-safe"  # type: ignore[union-attr]
    assert "temp-safe" in str(model.data(first_child, Qt.ItemDataRole.DisplayRole))


def test_results_tree_model_selects_category_and_child_items() -> None:
    model = ResultsTreeModel()
    model.set_findings(sample_findings())

    temp_category = model.index(0, 0)
    temp_review = model.index(1, 0, temp_category)

    assert (
        model.data(temp_category, Qt.ItemDataRole.CheckStateRole)
        == Qt.CheckState.PartiallyChecked
    )
    assert tuple(item.id for item in model.selected_findings()) == ("temp-safe",)

    assert model.setData(temp_review, Qt.CheckState.Checked, Qt.ItemDataRole.CheckStateRole)
    assert model.data(temp_category, Qt.ItemDataRole.CheckStateRole) == Qt.CheckState.Checked
    assert tuple(item.id for item in model.selected_findings()) == ("temp-safe", "temp-review")

    assert model.setData(temp_category, Qt.CheckState.Unchecked, Qt.ItemDataRole.CheckStateRole)
    assert tuple(item.id for item in model.selected_findings()) == ()
    assert model.data(temp_category, Qt.ItemDataRole.CheckStateRole) == Qt.CheckState.Unchecked


def test_results_tree_model_emits_child_check_state_updates_for_bulk_selection() -> None:
    model = ResultsTreeModel()
    model.set_findings(sample_findings())
    spy = QSignalSpy(model.dataChanged)

    model.select_all_cleanable()

    temp_category = model.index(0, 0)
    temp_review = model.index(1, 0, temp_category)
    assert model.data(temp_review, Qt.ItemDataRole.CheckStateRole) == Qt.CheckState.Checked
    assert any(
        spy.at(index)[0] == temp_review or spy.at(index)[1] == temp_review
        for index in range(spy.count())
    )

    spy = QSignalSpy(model.dataChanged)
    model.clear_selection()

    temp_safe = model.index(0, 0, temp_category)
    assert model.data(temp_safe, Qt.ItemDataRole.CheckStateRole) == Qt.CheckState.Unchecked
    assert any(
        spy.at(index)[0] == temp_safe or spy.at(index)[1] == temp_safe
        for index in range(spy.count())
    )


def test_results_tree_model_rejects_read_only_registry_selection() -> None:
    model = ResultsTreeModel()
    model.set_findings(sample_findings())

    registry_category = model.index(2, 0)
    registry_child = model.index(0, 0, registry_category)

    assert model.data(registry_category, Qt.ItemDataRole.CheckStateRole) is None
    assert model.data(registry_child, Qt.ItemDataRole.CheckStateRole) is None
    assert not model.setData(registry_child, Qt.CheckState.Checked, Qt.ItemDataRole.CheckStateRole)
    assert "registry-key" not in {item.id for item in model.selected_findings()}


def test_results_tree_model_filters_children_but_preserves_category_context() -> None:
    model = ResultsTreeModel()
    model.set_findings(sample_findings())

    model.set_filter_text("browser")

    assert model.rowCount() == 1
    browser_category = model.index(0, 0)
    assert "浏览器缓存" in str(model.data(browser_category, Qt.ItemDataRole.DisplayRole))
    assert model.rowCount(browser_category) == 1
    assert model.finding_for_index(model.index(0, 0, browser_category)).id == "browser-cache"  # type: ignore[union-attr]

    model.set_filter_text("")
    assert model.rowCount() == 3
