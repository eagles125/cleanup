"""Scan results review panel."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QPersistentModelIndex, Qt, Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from cleanup_assistant.core.models import CleanupFinding, FindingKind, SafetyLevel


class ResultsTableModel(QAbstractTableModel):
    """Small table model for visible scan findings."""

    HEADERS = ("选择", "名称", "类别", "位置", "大小", "风险", "建议")

    selection_changed = Signal()

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        selected_ids: set[str] | None = None,
        is_cleanable: Callable[[CleanupFinding], bool] | None = None,
    ) -> None:
        super().__init__(parent)
        self._findings: list[CleanupFinding] = []
        self._selected_ids = selected_ids if selected_ids is not None else set()
        self._is_cleanable = is_cleanable or (lambda _finding: False)

    def set_findings(self, findings: tuple[CleanupFinding, ...]) -> None:
        self.beginResetModel()
        self._findings = list(findings)
        self.endResetModel()

    def append_findings(self, findings: tuple[CleanupFinding, ...]) -> None:
        if not findings:
            return
        start = len(self._findings)
        end = start + len(findings) - 1
        self.beginInsertRows(QModelIndex(), start, end)
        self._findings.extend(findings)
        self.endInsertRows()

    def finding_at(self, row: int) -> CleanupFinding | None:
        if row < 0 or row >= len(self._findings):
            return None
        return self._findings[row]

    def rowCount(  # noqa: N802
        self,
        parent: QModelIndex | QPersistentModelIndex | None = None,
    ) -> int:
        if parent is not None and parent.isValid():
            return 0
        return len(self._findings)

    def columnCount(  # noqa: N802
        self,
        parent: QModelIndex | QPersistentModelIndex | None = None,
    ) -> int:
        if parent is not None and parent.isValid():
            return 0
        return len(self.HEADERS)

    def data(
        self,
        index: QModelIndex | QPersistentModelIndex,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> object:
        if not index.isValid():
            return None
        finding = self.finding_at(index.row())
        if finding is None:
            return None
        if index.column() == 0:
            if role == Qt.ItemDataRole.CheckStateRole and self._is_cleanable(finding):
                return (
                    Qt.CheckState.Checked
                    if finding.id in self._selected_ids
                    else Qt.CheckState.Unchecked
                )
            if role == Qt.ItemDataRole.DisplayRole:
                return ""
            return None
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        values = (
            finding.display_name,
            finding.category_id,
            finding.location,
            "" if finding.estimated_size_bytes is None else str(finding.estimated_size_bytes),
            finding.safety.value,
            finding.recommendation,
        )
        return values[index.column() - 1]

    def setData(  # noqa: N802
        self,
        index: QModelIndex | QPersistentModelIndex,
        value: object,
        role: int = Qt.ItemDataRole.EditRole,
    ) -> bool:
        if (
            not index.isValid()
            or index.column() != 0
            or role != Qt.ItemDataRole.CheckStateRole
        ):
            return False
        finding = self.finding_at(index.row())
        if finding is None or not self._is_cleanable(finding):
            return False

        if value is Qt.CheckState.Checked:
            self._selected_ids.add(finding.id)
        else:
            self._selected_ids.discard(finding.id)
        self.dataChanged.emit(index, index, [Qt.ItemDataRole.CheckStateRole])
        self.selection_changed.emit()
        return True

    def flags(self, index: QModelIndex | QPersistentModelIndex) -> Qt.ItemFlag:  # noqa: N802
        flags = super().flags(index)
        if not index.isValid() or index.column() != 0:
            return flags
        finding = self.finding_at(index.row())
        if finding is not None and self._is_cleanable(finding):
            return flags | Qt.ItemFlag.ItemIsUserCheckable
        return flags

    def refresh_selection(self) -> None:
        if not self._findings:
            return
        self.dataChanged.emit(
            self.index(0, 0),
            self.index(len(self._findings) - 1, 0),
            [Qt.ItemDataRole.CheckStateRole],
        )

    def headerData(  # noqa: N802
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> object:
        if orientation is Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return self.HEADERS[section]
        return None


class ResultsPanel(QWidget):
    """Widget for reviewing scan findings before cleanup planning."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._findings: list[CleanupFinding] = []
        self._visible_findings: list[CleanupFinding] = []
        self._selected_ids: set[str] = set()
        self._dynamic_labels: list[QLabel] = []
        self._category_counts: Counter[str] = Counter()
        self._category_labels: dict[str, QLabel] = {}
        self._badge_row = 0

        self.search_line_edit = QLineEdit()
        self.search_line_edit.setObjectName("resultsSearchLineEdit")
        self.search_line_edit.setPlaceholderText("搜索")
        self.search_line_edit.textChanged.connect(self._apply_filter)

        self.table = QTableView()
        self.table.setObjectName("resultsTable")
        self.table_model = ResultsTableModel(
            self,
            selected_ids=self._selected_ids,
            is_cleanable=self._is_cleanable,
        )
        self.table_model.selection_changed.connect(self._update_selection_summary)
        self.table.setModel(self.table_model)
        self.table.selectionModel().currentRowChanged.connect(self._update_details_from_index)

        self.select_all_button = QPushButton("选择可清理项")
        self.select_all_button.setObjectName("selectAllResultsButton")
        self.select_all_button.clicked.connect(self._select_all_cleanable)

        self.clear_selection_button = QPushButton("清空选择")
        self.clear_selection_button.setObjectName("clearResultsSelectionButton")
        self.clear_selection_button.clicked.connect(self._clear_selection)

        self.selection_summary_label = QLabel("已选 0 项")
        self.selection_summary_label.setObjectName("selectionSummaryLabel")

        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("scanProgressBar")

        self.cancel_scan_button = QPushButton("取消扫描")
        self.cancel_scan_button.setObjectName("cancelScanButton")

        self.details_label = QLabel()
        self.details_label.setObjectName("findingDetailsLabel")
        self.details_label.setWordWrap(True)

        self.counts_layout = QGridLayout()
        self.badges_layout = QGridLayout()
        self._build_layout()

    def set_findings(self, findings: tuple[CleanupFinding, ...]) -> None:
        """Replace the current findings and refresh review state."""

        self._findings = list(findings)
        self._selected_ids.clear()
        self._selected_ids.update(
            finding.id
            for finding in findings
            if finding.selected_by_default and self._is_cleanable(finding)
        )
        self._rebuild_summary_labels()
        self._apply_filter()
        self._update_selection_summary()
        if self._visible_findings:
            self._show_details(self._visible_findings[0])

    def append_findings(self, findings: tuple[CleanupFinding, ...]) -> None:
        """Append a scan batch without rebuilding the full table."""

        if not findings:
            return
        had_visible_findings = bool(self._visible_findings)
        self._findings.extend(findings)
        self._selected_ids.update(
            finding.id
            for finding in findings
            if finding.selected_by_default and self._is_cleanable(finding)
        )
        self._append_summary_labels(findings)

        term = self.search_line_edit.text().casefold()
        visible_batch = (
            tuple(finding for finding in findings if self._matches(finding, term))
            if term
            else findings
        )
        self._visible_findings.extend(visible_batch)
        self.table_model.append_findings(visible_batch)
        self._update_selection_summary()
        if not had_visible_findings and visible_batch:
            self._show_details(visible_batch[0])

    def selected_findings(self) -> tuple[CleanupFinding, ...]:
        """Return selected cleanable findings for cleanup planning."""

        return tuple(
            finding
            for finding in self._findings
            if finding.id in self._selected_ids and self._is_cleanable(finding)
        )

    def _build_layout(self) -> None:
        root = QVBoxLayout(self)
        toolbar = QHBoxLayout()
        toolbar.addWidget(self.search_line_edit)
        toolbar.addWidget(self.select_all_button)
        toolbar.addWidget(self.clear_selection_button)
        toolbar.addWidget(self.selection_summary_label)
        toolbar.addWidget(self.progress_bar)
        toolbar.addWidget(self.cancel_scan_button)
        root.addLayout(toolbar)
        root.addLayout(self.counts_layout)
        root.addLayout(self.badges_layout)
        root.addWidget(self.table)
        root.addWidget(self.details_label)

    def _apply_filter(self) -> None:
        term = self.search_line_edit.text().casefold()
        if term:
            self._visible_findings = [
                finding for finding in self._findings if self._matches(finding, term)
            ]
        else:
            self._visible_findings = list(self._findings)
        self.table_model.set_findings(tuple(self._visible_findings))
        if self._visible_findings:
            self._show_details(self._visible_findings[0])
        else:
            self.details_label.clear()

    def _rebuild_summary_labels(self) -> None:
        for label in self._dynamic_labels:
            label.setParent(None)
        self._dynamic_labels.clear()
        self._category_counts.clear()
        self._category_labels.clear()
        self._badge_row = 0

        self._append_summary_labels(tuple(self._findings))

    def _append_summary_labels(self, findings: tuple[CleanupFinding, ...]) -> None:
        for category_id, count in Counter(finding.category_id for finding in findings).items():
            self._category_counts[category_id] += count
            label = self._category_labels.get(category_id)
            if label is None:
                label = QLabel()
                label.setObjectName(f"categoryCountLabel_{category_id}")
                self.counts_layout.addWidget(label, len(self._category_labels), 0)
                self._dynamic_labels.append(label)
                self._category_labels[category_id] = label
            label.setText(f"{category_id}: {self._category_counts[category_id]}")

        for finding in findings:
            if finding.safety is SafetyLevel.READ_ONLY:
                label = QLabel("只读")
                label.setObjectName(f"readOnlyBadge_{finding.id}")
            elif finding.safety is SafetyLevel.REVIEW:
                label = QLabel("需审查")
                label.setObjectName(f"riskBadge_{finding.id}")
            else:
                continue
            self.badges_layout.addWidget(label, self._badge_row, 0)
            self._dynamic_labels.append(label)
            self._badge_row += 1

    def _update_details_from_index(self, current: QModelIndex, _previous: QModelIndex) -> None:
        finding = self.table_model.finding_at(current.row())
        if finding is not None:
            self._show_details(finding)

    def _show_details(self, finding: CleanupFinding) -> None:
        evidence = "\n".join(finding.evidence)
        self.details_label.setText(
            f"{finding.display_name}\n{finding.location}\n{finding.recommendation}\n{evidence}"
        )

    def _select_all_cleanable(self) -> None:
        self._selected_ids.clear()
        self._selected_ids.update(
            finding.id for finding in self._findings if self._is_cleanable(finding)
        )
        self.table_model.refresh_selection()
        self._update_selection_summary()

    def _clear_selection(self) -> None:
        self._selected_ids.clear()
        self.table_model.refresh_selection()
        self._update_selection_summary()

    def _update_selection_summary(self) -> None:
        self.selection_summary_label.setText(f"已选 {len(self.selected_findings())} 项")

    def _matches(self, finding: CleanupFinding, term: str) -> bool:
        haystack = " ".join(
            (
                finding.id,
                finding.display_name,
                finding.category_id,
                finding.location,
                finding.safety.value,
                finding.recommendation,
                " ".join(finding.evidence),
            )
        ).casefold()
        return term in haystack

    def _is_cleanable(self, finding: CleanupFinding) -> bool:
        return finding.safety is not SafetyLevel.READ_ONLY and finding.kind in (
            FindingKind.FILE,
            FindingKind.DIRECTORY,
            FindingKind.RECYCLE_BIN_ITEM,
        )
