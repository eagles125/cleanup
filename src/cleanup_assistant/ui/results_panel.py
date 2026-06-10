"""Scan results review panel."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QModelIndex, Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSplitter,
    QTableView,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from cleanup_assistant.core.models import CleanupFinding, SafetyLevel
from cleanup_assistant.ui.results_models import (
    CategorySummary,
    ResultsTreeModel,
    SummaryTableModel,
    build_category_summaries,
    filter_findings,
    format_size,
)


@dataclass(frozen=True, slots=True)
class ResultsSummary:
    """Aggregated result state for overview dashboards."""

    total_count: int
    selected_count: int
    review_count: int
    read_only_count: int
    total_size_bytes: int
    selected_size_bytes: int


class CheckableResultsTreeView(QTreeView):
    """Tree view that lets users toggle selectable rows by clicking the row."""

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return
        position = event.position().toPoint()
        index = self.indexAt(position)
        model = self.model()
        if not index.isValid() or model is None:
            super().mousePressEvent(event)
            return
        if self._is_expander_click(index, position):
            super().mousePressEvent(event)
            return
        current_state = model.data(index, Qt.ItemDataRole.CheckStateRole)
        if current_state is None:
            super().mousePressEvent(event)
            return
        self.setCurrentIndex(index)
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            super().mouseReleaseEvent(event)
            return
        position = event.position().toPoint()
        index = self.indexAt(position)
        model = self.model()
        if not index.isValid() or model is None:
            super().mouseReleaseEvent(event)
            return
        if self._is_expander_click(index, position):
            super().mouseReleaseEvent(event)
            return
        current_state = model.data(index, Qt.ItemDataRole.CheckStateRole)
        if current_state is None:
            super().mouseReleaseEvent(event)
            return
        next_state = (
            Qt.CheckState.Unchecked
            if current_state == Qt.CheckState.Checked
            else Qt.CheckState.Checked
        )
        model.setData(index, next_state, Qt.ItemDataRole.CheckStateRole)
        event.accept()

    def _is_expander_click(self, index: QModelIndex, position: object) -> bool:
        return self.model().hasChildren(index) and position.x() < self.visualRect(index).left()


class ResultsPanel(QWidget):
    """Widget for reviewing scan findings before cleanup planning."""

    summary_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._findings: tuple[CleanupFinding, ...] = ()
        self._visible_findings: tuple[CleanupFinding, ...] = ()

        self.search_line_edit = QLineEdit()
        self.search_line_edit.setObjectName("resultsSearchLineEdit")
        self.search_line_edit.setPlaceholderText("搜索名称、路径、分类、风险、建议")
        self.search_line_edit.textChanged.connect(self._apply_filter)

        self.select_all_button = QPushButton("选择可清理项")
        self.select_all_button.setObjectName("selectAllResultsButton")
        self.select_all_button.clicked.connect(self._select_all_cleanable)

        self.clear_selection_button = QPushButton("清空选择")
        self.clear_selection_button.setObjectName("clearResultsSelectionButton")
        self.clear_selection_button.clicked.connect(self._clear_selection)

        self.selection_summary_label = QLabel("匹配 0 / 总计 0，已选 0 项，预计释放 0 B")
        self.selection_summary_label.setObjectName("selectionSummaryLabel")

        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("scanProgressBar")

        self.cancel_scan_button = QPushButton("取消扫描")
        self.cancel_scan_button.setObjectName("cancelScanButton")

        self.tree = CheckableResultsTreeView()
        self.tree.setObjectName("resultsTree")
        self.tree_model = ResultsTreeModel(self)
        self.table_model = self.tree_model
        self.tree_model.selection_changed.connect(self._refresh_after_selection_change)
        self.tree.setModel(self.tree_model)
        self.tree.selectionModel().currentChanged.connect(self._update_details_from_index)

        self.scan_summary_table = QTableView()
        self.scan_summary_table.setObjectName("scanSummaryTable")
        self.scan_summary_model = SummaryTableModel(mode="scan", parent=self)
        self.scan_summary_table.setModel(self.scan_summary_model)

        self.selected_summary_table = QTableView()
        self.selected_summary_table.setObjectName("selectedSummaryTable")
        self.selected_summary_model = SummaryTableModel(mode="selected", parent=self)
        self.selected_summary_table.setModel(self.selected_summary_model)

        self.details_label = QLabel("暂无扫描结果")
        self.details_label.setObjectName("findingDetailsLabel")
        self.details_label.setWordWrap(True)

        self._build_layout()

    def set_findings(self, findings: tuple[CleanupFinding, ...]) -> None:
        """Replace the current findings and refresh review state."""

        self._findings = tuple(findings)
        self.tree_model.set_findings(self._findings)
        self._apply_filter()
        self.tree.expandAll()
        self.summary_changed.emit()

    def append_findings(self, findings: tuple[CleanupFinding, ...]) -> None:
        """Append a scan batch and refresh the categorized view."""

        if not findings:
            return
        self.set_findings(self._findings + tuple(findings))

    def remove_findings_by_id(self, finding_ids: frozenset[str]) -> None:
        """Remove findings that were confirmed cleaned from the review state."""

        if not finding_ids:
            return
        self._findings = tuple(
            finding for finding in self._findings if finding.id not in finding_ids
        )
        self._visible_findings = filter_findings(
            self._findings,
            self.search_line_edit.text(),
        )
        self.tree_model.remove_findings_by_id(finding_ids)
        self.tree.expandAll()
        self._refresh_summaries()
        self._update_selection_summary()
        self._show_default_details()
        self.summary_changed.emit()

    def selected_findings(self) -> tuple[CleanupFinding, ...]:
        """Return selected cleanable findings for cleanup planning."""

        return self.tree_model.selected_findings()

    def summary(self) -> ResultsSummary:
        """Return aggregate result state for the overview page."""

        selected = self.selected_findings()
        return ResultsSummary(
            total_count=len(self._findings),
            selected_count=len(selected),
            review_count=sum(
                1 for finding in self._findings if finding.safety is SafetyLevel.REVIEW
            ),
            read_only_count=sum(
                1 for finding in self._findings if finding.safety is SafetyLevel.READ_ONLY
            ),
            total_size_bytes=sum(finding.estimated_size_bytes or 0 for finding in self._findings),
            selected_size_bytes=sum(finding.estimated_size_bytes or 0 for finding in selected),
        )

    def _build_layout(self) -> None:
        root = QVBoxLayout(self)

        toolbar = QHBoxLayout()
        toolbar.addWidget(self.search_line_edit)
        toolbar.addWidget(self.select_all_button)
        toolbar.addWidget(self.clear_selection_button)
        toolbar.addWidget(self.progress_bar)
        toolbar.addWidget(self.cancel_scan_button)
        root.addLayout(toolbar)
        root.addWidget(self.selection_summary_label)

        summary_row = QHBoxLayout()
        summary_row.addWidget(self.scan_summary_table)
        summary_row.addWidget(self.selected_summary_table)
        root.addLayout(summary_row)

        splitter = QSplitter()
        splitter.addWidget(self.tree)
        splitter.addWidget(self.details_label)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        root.addWidget(splitter)

    def _apply_filter(self) -> None:
        query = self.search_line_edit.text()
        self._visible_findings = filter_findings(self._findings, query)
        self.tree_model.set_filter_text(query)
        self.tree.expandAll()
        self._refresh_summaries()
        self._update_selection_summary()
        self._show_default_details()

    def _refresh_after_selection_change(self) -> None:
        self._refresh_summaries()
        self._update_selection_summary()
        self.summary_changed.emit()

    def _refresh_summaries(self) -> None:
        summaries = build_category_summaries(
            self._visible_findings,
            selected_ids=frozenset(finding.id for finding in self.selected_findings()),
        )
        self.scan_summary_model.set_summaries(summaries)
        self.selected_summary_model.set_summaries(summaries)

    def _update_selection_summary(self) -> None:
        selected = self.selected_findings()
        selected_size = sum(finding.estimated_size_bytes or 0 for finding in selected)
        self.selection_summary_label.setText(
            f"匹配 {len(self._visible_findings)} / 总计 {len(self._findings)}，"
            f"已选 {len(selected)} 项，预计释放 {format_size(selected_size)}"
        )

    def _update_details_from_index(
        self,
        current: QModelIndex,
        _previous: QModelIndex,
    ) -> None:
        finding = self.tree_model.finding_for_index(current)
        if finding is not None:
            self._show_finding_details(finding)
            return
        summary = self.tree_model.summary_for_index(current)
        if summary is not None:
            self._show_category_details(summary)

    def _show_default_details(self) -> None:
        if self.tree_model.rowCount() == 0:
            self.details_label.setText("暂无匹配结果")
            return
        first_category = self.tree_model.index(0, 0)
        if self.tree_model.rowCount(first_category) > 0:
            first_finding = self.tree_model.finding_for_index(
                self.tree_model.index(0, 0, first_category)
            )
            if first_finding is not None:
                self._show_finding_details(first_finding)
                return
        summary = self.tree_model.summary_for_index(first_category)
        if summary is not None:
            self._show_category_details(summary)

    def _show_finding_details(self, finding: CleanupFinding) -> None:
        evidence = "\n".join(finding.evidence)
        size = (
            "未知"
            if finding.estimated_size_bytes is None
            else format_size(finding.estimated_size_bytes)
        )
        elevation = "是" if finding.requires_elevation else "否"
        self.details_label.setText(
            f"{finding.display_name}\n"
            f"位置：{finding.location}\n"
            f"大小：{size}\n"
            f"风险：{finding.safety.value}\n"
            f"需要管理员权限：{elevation}\n"
            f"建议：{finding.recommendation}\n"
            f"证据：{evidence}"
        )

    def _show_category_details(self, summary: CategorySummary) -> None:
        self.details_label.setText(
            f"{summary.label}\n"
            f"文件个数：{summary.file_count}\n"
            f"目录个数：{summary.directory_count}\n"
            f"只读项数：{summary.read_only_count}\n"
            f"总项数：{summary.total_count}\n"
            f"预计大小：{format_size(summary.total_size_bytes)}\n"
            f"已选总项数：{summary.selected_total_count}\n"
            f"已选预计释放：{format_size(summary.selected_size_bytes)}"
        )

    def _select_all_cleanable(self) -> None:
        self.tree_model.select_all_cleanable()

    def _clear_selection(self) -> None:
        self.tree_model.clear_selection()
