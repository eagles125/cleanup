import pytest
from cleanup_assistant.ui.strategy_panel import StrategyPanel
from PySide6.QtWidgets import QCheckBox, QComboBox, QSpinBox
from pytestqt.qtbot import QtBot

from cleanup_assistant.core.models import CleanupStrategy, SafetyLevel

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
