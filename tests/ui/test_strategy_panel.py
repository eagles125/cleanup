from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QComboBox, QPushButton, QSpinBox
from pytestqt.qtbot import QtBot

from cleanup_assistant.config.store import JsonStrategyStore
from cleanup_assistant.core.models import CleanupStrategy, SafetyLevel
from cleanup_assistant.ui.main_window import MainWindow, build_main_window
from cleanup_assistant.ui.strategy_panel import StrategyPanel

pytestmark = pytest.mark.ui


def modified_strategy() -> CleanupStrategy:
    return CleanupStrategy(
        version=1,
        enabled_categories=frozenset({"logs", "registry"}),
        default_selected_categories=frozenset({"logs"}),
        maximum_default_safety=SafetyLevel.SAFE,
        skip_recent_hours=72,
        preview_only=True,
        include_third_party=False,
        include_registry_scan=True,
        excluded_paths=frozenset({r"C:\Users\Ada\AppData\Local\Temp\Pinned"}),
    )


def test_strategy_panel_initializes_core_controls_from_strategy(qtbot: QtBot) -> None:
    panel = StrategyPanel(modified_strategy())
    qtbot.addWidget(panel)
    panel.show()

    preview_only = panel.findChild(QCheckBox, "previewOnlyCheckBox")
    registry_scan = panel.findChild(QCheckBox, "registryScanCheckBox")
    third_party_scan = panel.findChild(QCheckBox, "thirdPartyScanCheckBox")
    skip_recent_hours = panel.findChild(QSpinBox, "skipRecentHoursSpinBox")
    risk_threshold = panel.findChild(QComboBox, "riskThresholdComboBox")
    logs_enabled = panel.findChild(QCheckBox, "categoryEnabledCheckBox_logs")
    logs_default_selected = panel.findChild(QCheckBox, "categoryDefaultSelectedCheckBox_logs")
    registry_enabled = panel.findChild(QCheckBox, "categoryEnabledCheckBox_registry")
    registry_default_selected = panel.findChild(
        QCheckBox,
        "categoryDefaultSelectedCheckBox_registry",
    )

    assert preview_only is not None
    assert registry_scan is not None
    assert third_party_scan is not None
    assert skip_recent_hours is not None
    assert risk_threshold is not None
    assert logs_enabled is not None
    assert logs_default_selected is not None
    assert registry_enabled is not None
    assert registry_default_selected is not None

    assert preview_only.isChecked() is True
    assert registry_scan.isChecked() is True
    assert third_party_scan.isChecked() is False
    assert skip_recent_hours.value() == 72
    assert risk_threshold.currentData() in (SafetyLevel.SAFE, SafetyLevel.SAFE.value)
    assert logs_enabled.isChecked() is True
    assert logs_default_selected.isChecked() is True
    assert registry_enabled.isChecked() is True
    assert registry_default_selected.isChecked() is False


def test_strategy_panel_clears_default_selection_when_category_is_disabled(
    qtbot: QtBot,
) -> None:
    panel = StrategyPanel(modified_strategy())
    qtbot.addWidget(panel)

    logs_enabled = panel.findChild(QCheckBox, "categoryEnabledCheckBox_logs")
    logs_default_selected = panel.findChild(QCheckBox, "categoryDefaultSelectedCheckBox_logs")

    assert logs_enabled is not None
    assert logs_default_selected is not None

    logs_enabled.setChecked(False)

    assert logs_default_selected.isChecked() is False
    assert logs_default_selected.isEnabled() is False


def test_main_window_saves_modified_strategy_and_reloads_it(
    qtbot: QtBot,
    tmp_path: Path,
) -> None:
    store = JsonStrategyStore(tmp_path / "strategy.json")
    window = build_main_window(store)
    qtbot.addWidget(window)

    preview_only = window.findChild(QCheckBox, "previewOnlyCheckBox")
    registry_scan = window.findChild(QCheckBox, "registryScanCheckBox")
    third_party_scan = window.findChild(QCheckBox, "thirdPartyScanCheckBox")
    skip_recent_hours = window.findChild(QSpinBox, "skipRecentHoursSpinBox")
    risk_threshold = window.findChild(QComboBox, "riskThresholdComboBox")
    installer_enabled = window.findChild(QCheckBox, "categoryEnabledCheckBox_installer_cache")
    logs_default_selected = window.findChild(QCheckBox, "categoryDefaultSelectedCheckBox_logs")
    save_button = window.findChild(QPushButton, "saveStrategyButton")

    assert preview_only is not None
    assert registry_scan is not None
    assert third_party_scan is not None
    assert skip_recent_hours is not None
    assert risk_threshold is not None
    assert installer_enabled is not None
    assert logs_default_selected is not None
    assert save_button is not None

    preview_only.setChecked(True)
    registry_scan.setChecked(False)
    third_party_scan.setChecked(False)
    skip_recent_hours.setValue(72)
    risk_threshold.setCurrentIndex(risk_threshold.findData(SafetyLevel.SAFE))
    installer_enabled.setChecked(True)
    logs_default_selected.setChecked(True)

    qtbot.mouseClick(save_button, Qt.MouseButton.LeftButton)

    reloaded_window = build_main_window(store)
    qtbot.addWidget(reloaded_window)
    reloaded_strategy = reloaded_window.strategy_panel.strategy()

    assert reloaded_strategy.preview_only is True
    assert reloaded_strategy.include_registry_scan is False
    assert reloaded_strategy.include_third_party is False
    assert reloaded_strategy.skip_recent_hours == 72
    assert reloaded_strategy.maximum_default_safety is SafetyLevel.SAFE
    assert "installer_cache" in reloaded_strategy.enabled_categories
    assert "logs" in reloaded_strategy.default_selected_categories


def test_main_window_uses_default_strategy_when_config_is_invalid(
    qtbot: QtBot,
    tmp_path: Path,
) -> None:
    strategy_path = tmp_path / "strategy.json"
    strategy_path.write_text("{broken json", encoding="utf-8")

    window = build_main_window(JsonStrategyStore(strategy_path))
    qtbot.addWidget(window)

    assert window.strategy_panel.strategy().version == 1
    assert "默认安全策略" in window.statusBar().currentMessage()


def test_main_window_reports_save_failures(qtbot: QtBot) -> None:
    def fail_to_save(_strategy: CleanupStrategy) -> None:
        raise OSError("disk is read-only")

    window = MainWindow(modified_strategy(), save_strategy=fail_to_save)
    qtbot.addWidget(window)

    assert window.save_strategy() is False
    assert "保存失败" in window.statusBar().currentMessage()
