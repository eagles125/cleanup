"""Run log history panel."""

from __future__ import annotations

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QPersistentModelIndex, Qt
from PySide6.QtWidgets import QLabel, QTableView, QVBoxLayout, QWidget

from cleanup_assistant.core.logging_store import JsonLinesLogStore, RunLogSummary


class LogTableModel(QAbstractTableModel):
    """Table model for recent run log summaries."""

    HEADERS = ("运行", "类型", "开始时间", "完成", "跳过", "失败", "取消", "释放字节")

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._summaries: list[RunLogSummary] = []

    def set_summaries(self, summaries: tuple[RunLogSummary, ...]) -> None:
        self.beginResetModel()
        self._summaries = list(summaries)
        self.endResetModel()

    def summary_at(self, row: int) -> RunLogSummary | None:
        if row < 0 or row >= len(self._summaries):
            return None
        return self._summaries[row]

    def rowCount(  # noqa: N802
        self,
        parent: QModelIndex | QPersistentModelIndex | None = None,
    ) -> int:
        if parent is not None and parent.isValid():
            return 0
        return len(self._summaries)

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
        if not index.isValid() or role != Qt.ItemDataRole.DisplayRole:
            return None
        summary = self.summary_at(index.row())
        if summary is None:
            return None
        values = (
            summary.run_id,
            summary.run_type.value,
            summary.started_at,
            str(summary.completed_count),
            str(summary.skipped_count),
            str(summary.failed_count),
            str(summary.cancelled_count),
            str(summary.bytes_freed),
        )
        return values[index.column()]

    def headerData(  # noqa: N802
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> object:
        if orientation is Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return self.HEADERS[section]
        return None


class LogPanel(QWidget):
    """Widget for viewing cleanup run history and problem details."""

    def __init__(
        self,
        *,
        store: JsonLinesLogStore,
        limit: int = 50,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._store = store
        self._limit = limit

        self.summary_label = QLabel()
        self.summary_label.setObjectName("logSummaryLabel")
        self.path_label = QLabel()
        self.path_label.setObjectName("logPathLabel")
        self.detail_label = QLabel()
        self.detail_label.setObjectName("logDetailLabel")
        self.detail_label.setWordWrap(True)

        self.table = QTableView()
        self.table.setObjectName("logHistoryTable")
        self.table_model = LogTableModel(self)
        self.table.setModel(self.table_model)
        self.table.selectionModel().currentRowChanged.connect(self._update_details_from_index)

        self._build_layout()
        self.refresh()

    def refresh(self) -> None:
        """Reload latest persisted run summaries."""

        summaries = self._store.latest_summaries(limit=self._limit)
        totals = self._store.summary_totals(limit=self._limit)
        self.summary_label.setText(
            "运行 {runs} 次，完成 {completed}，跳过 {skipped}，失败 {failed}，"
            "取消 {cancelled}，释放 {bytes_freed} 字节".format(**totals)
        )
        self.path_label.setText(f"日志位置：{self._store.path}")
        self.table_model.set_summaries(summaries)
        if summaries:
            self._show_details(summaries[0])
        else:
            self.detail_label.setText("暂无日志。")

    def _build_layout(self) -> None:
        layout = QVBoxLayout(self)
        layout.addWidget(self.summary_label)
        layout.addWidget(self.path_label)
        layout.addWidget(self.table)
        layout.addWidget(self.detail_label)

    def _update_details_from_index(self, current: QModelIndex, _previous: QModelIndex) -> None:
        summary = self.table_model.summary_at(current.row())
        if summary is not None:
            self._show_details(summary)

    def _show_details(self, summary: RunLogSummary) -> None:
        problems = "\n".join(summary.problem_events) if summary.problem_events else "无失败或跳过。"
        self.detail_label.setText(
            f"{summary.run_id}\n"
            f"{summary.run_type.value}\n"
            f"{summary.started_at} -> {summary.finished_at}\n"
            f"{problems}"
        )
