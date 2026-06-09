"""Strategy configuration panel."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from cleanup_assistant.config.defaults import SUPPORTED_STRATEGY_VERSION
from cleanup_assistant.core.models import CleanupStrategy, SafetyLevel
from cleanup_assistant.ui.models import StrategyCategoryState, StrategyState


class StrategyPanel(QWidget):
    """Widget for viewing and editing cleanup strategy settings."""

    def __init__(self, strategy: CleanupStrategy, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._excluded_paths = strategy.excluded_paths
        self._category_enabled_controls: dict[str, QCheckBox] = {}
        self._category_default_controls: dict[str, QCheckBox] = {}

        self.preview_only_check_box = QCheckBox("仅预览，不执行清理")
        self.preview_only_check_box.setObjectName("previewOnlyCheckBox")

        self.registry_scan_check_box = QCheckBox("包含注册表扫描（只读）")
        self.registry_scan_check_box.setObjectName("registryScanCheckBox")

        self.third_party_scan_check_box = QCheckBox("包含第三方应用缓存扫描")
        self.third_party_scan_check_box.setObjectName("thirdPartyScanCheckBox")

        self.skip_recent_hours_spin_box = QSpinBox()
        self.skip_recent_hours_spin_box.setObjectName("skipRecentHoursSpinBox")
        self.skip_recent_hours_spin_box.setRange(0, 24 * 365)
        self.skip_recent_hours_spin_box.setSuffix(" 小时")

        self.risk_threshold_combo_box = QComboBox()
        self.risk_threshold_combo_box.setObjectName("riskThresholdComboBox")
        self.risk_threshold_combo_box.addItem("安全", SafetyLevel.SAFE)
        self.risk_threshold_combo_box.addItem("谨慎", SafetyLevel.CAUTION)

        self.save_button = QPushButton("保存策略")
        self.save_button.setObjectName("saveStrategyButton")

        self._build_layout(StrategyState.from_strategy(strategy))
        self.set_strategy(strategy)

    def strategy(self) -> CleanupStrategy:
        """Return the currently edited strategy."""

        categories = tuple(
            StrategyCategoryState(
                category_id=category_id,
                label=enabled_control.text(),
                enabled=enabled_control.isChecked(),
                default_selected=self._category_default_controls[category_id].isChecked(),
            )
            for category_id, enabled_control in self._category_enabled_controls.items()
        )
        state = StrategyState(
            version=SUPPORTED_STRATEGY_VERSION,
            categories=categories,
            maximum_default_safety=self._selected_safety(),
            skip_recent_hours=self.skip_recent_hours_spin_box.value(),
            preview_only=self.preview_only_check_box.isChecked(),
            include_third_party=self.third_party_scan_check_box.isChecked(),
            include_registry_scan=self.registry_scan_check_box.isChecked(),
            excluded_paths=self._excluded_paths,
        )
        return state.to_strategy()

    def set_strategy(self, strategy: CleanupStrategy) -> None:
        """Update controls from a strategy."""

        state = StrategyState.from_strategy(strategy)
        self._excluded_paths = state.excluded_paths
        self.preview_only_check_box.setChecked(state.preview_only)
        self.registry_scan_check_box.setChecked(state.include_registry_scan)
        self.third_party_scan_check_box.setChecked(state.include_third_party)
        self.skip_recent_hours_spin_box.setValue(state.skip_recent_hours)
        self._set_selected_safety(state.maximum_default_safety)

        for category in state.categories:
            enabled_control = self._category_enabled_controls.get(category.category_id)
            default_control = self._category_default_controls.get(category.category_id)
            if enabled_control is None or default_control is None:
                continue
            enabled_control.setChecked(category.enabled)
            default_control.setChecked(category.default_selected)
            self._sync_default_control(default_control, category.enabled)

    def _build_layout(self, state: StrategyState) -> None:
        root_layout = QVBoxLayout(self)
        root_layout.addWidget(self._build_options_group())
        root_layout.addWidget(self._build_categories_group(state.categories))
        root_layout.addWidget(self.save_button)
        root_layout.addStretch(1)

    def _build_options_group(self) -> QGroupBox:
        group = QGroupBox("策略")
        layout = QFormLayout(group)
        layout.addRow(self.preview_only_check_box)
        layout.addRow(self.registry_scan_check_box)
        layout.addRow(self.third_party_scan_check_box)
        layout.addRow("跳过最近修改文件", self.skip_recent_hours_spin_box)
        layout.addRow("默认选择风险上限", self.risk_threshold_combo_box)
        return group

    def _build_categories_group(
        self,
        categories: tuple[StrategyCategoryState, ...],
    ) -> QGroupBox:
        group = QGroupBox("分类")
        layout = QGridLayout(group)
        layout.addWidget(QLabel("类别"), 0, 0)
        layout.addWidget(QLabel("启用扫描"), 0, 1)
        layout.addWidget(QLabel("默认选中"), 0, 2)

        for row, category in enumerate(categories, start=1):
            label = QLabel(category.label)
            enabled = QCheckBox(category.label)
            enabled.setObjectName(f"categoryEnabledCheckBox_{category.category_id}")
            enabled.setChecked(category.enabled)
            default_selected = QCheckBox(category.label)
            default_selected.setObjectName(
                f"categoryDefaultSelectedCheckBox_{category.category_id}"
            )
            default_selected.setChecked(category.default_selected)
            default_selected.setEnabled(category.enabled)
            enabled.toggled.connect(
                lambda checked, control=default_selected: self._sync_default_control(
                    control,
                    checked,
                )
            )

            self._category_enabled_controls[category.category_id] = enabled
            self._category_default_controls[category.category_id] = default_selected

            layout.addWidget(label, row, 0)
            layout.addWidget(enabled, row, 1)
            layout.addWidget(default_selected, row, 2)

        return group

    def _sync_default_control(self, control: QCheckBox, enabled: bool) -> None:
        control.setEnabled(enabled)
        if not enabled:
            control.setChecked(False)

    def _selected_safety(self) -> SafetyLevel:
        data = self.risk_threshold_combo_box.currentData()
        if isinstance(data, SafetyLevel):
            return data
        if isinstance(data, str):
            return SafetyLevel(data)
        return SafetyLevel.CAUTION

    def _set_selected_safety(self, safety: SafetyLevel) -> None:
        index = self.risk_threshold_combo_box.findData(safety)
        if index < 0:
            index = self.risk_threshold_combo_box.findData(SafetyLevel.CAUTION)
        self.risk_threshold_combo_box.setCurrentIndex(index)
