"""Models and helpers for categorized scan result review."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from PySide6.QtCore import (
    QAbstractItemModel,
    QAbstractTableModel,
    QModelIndex,
    QPersistentModelIndex,
    Qt,
    Signal,
)

from cleanup_assistant.core.models import CleanupFinding, FindingKind, SafetyLevel

CATEGORY_LABELS = {
    "windows_temp": "Windows 临时文件",
    "user_temp": "用户临时文件",
    "browser_cache": "浏览器缓存",
    "app_cache": "应用缓存",
    "logs": "日志文件",
    "crash_dumps": "崩溃转储",
    "update_leftovers": "更新残留",
    "installer_cache": "安装器缓存",
    "thumbnails": "缩略图缓存",
    "recycle_bin": "回收站",
    "registry": "注册表扫描",
}


@dataclass(slots=True)
class CategorySummary:
    """Aggregated scan and selection counts for one category."""

    category_id: str
    label: str
    file_count: int = 0
    directory_count: int = 0
    read_only_count: int = 0
    total_count: int = 0
    total_size_bytes: int = 0
    selected_file_count: int = 0
    selected_directory_count: int = 0
    selected_total_count: int = 0
    selected_size_bytes: int = 0


@dataclass(slots=True)
class _TreeCategory:
    category_id: str
    label: str
    findings: tuple[CleanupFinding, ...]
    summary: CategorySummary


def category_label(category_id: str) -> str:
    """Return a user-facing category label."""

    return CATEGORY_LABELS.get(category_id, category_id)


def format_size(bytes_value: int) -> str:
    """Format byte counts for compact UI display."""

    value = float(bytes_value)
    units = ("B", "KB", "MB", "GB", "TB")
    unit = units[0]
    for unit in units:
        if value < 1024 or unit == units[-1]:
            break
        value /= 1024
    if unit == "B" or value.is_integer():
        return f"{int(value)} {unit}"
    return f"{value:.1f} {unit}"


def is_cleanable_finding(finding: CleanupFinding) -> bool:
    """Return whether a finding can be selected for cleanup."""

    return finding.safety is not SafetyLevel.READ_ONLY and finding.kind in (
        FindingKind.FILE,
        FindingKind.DIRECTORY,
        FindingKind.RECYCLE_BIN_ITEM,
    )


def build_category_summaries(
    findings: tuple[CleanupFinding, ...],
    *,
    selected_ids: frozenset[str],
) -> tuple[CategorySummary, ...]:
    """Build per-category scan and selected summaries."""

    summaries: defaultdict[str, CategorySummary] = defaultdict(_empty_summary)
    category_order: list[str] = []

    for finding in findings:
        if finding.category_id not in summaries:
            category_order.append(finding.category_id)
            summaries[finding.category_id] = CategorySummary(
                category_id=finding.category_id,
                label=category_label(finding.category_id),
            )
        summary = summaries[finding.category_id]
        size = finding.estimated_size_bytes or 0
        summary.total_count += 1
        summary.total_size_bytes += size

        if finding.kind is FindingKind.DIRECTORY:
            summary.directory_count += 1
        elif finding.safety is SafetyLevel.READ_ONLY or finding.kind is FindingKind.REGISTRY_KEY:
            summary.read_only_count += 1
        else:
            summary.file_count += 1

        if finding.id in selected_ids and is_cleanable_finding(finding):
            summary.selected_total_count += 1
            summary.selected_size_bytes += size
            if finding.kind is FindingKind.DIRECTORY:
                summary.selected_directory_count += 1
            else:
                summary.selected_file_count += 1

    return tuple(summaries[category_id] for category_id in category_order)


def filter_findings(
    findings: tuple[CleanupFinding, ...],
    query: str,
) -> tuple[CleanupFinding, ...]:
    """Filter findings by multi-keyword AND matching across user-facing fields."""

    terms = tuple(term.casefold() for term in query.split() if term.strip())
    if not terms:
        return findings
    return tuple(finding for finding in findings if _matches_terms(finding, terms))


class ResultsTreeModel(QAbstractItemModel):
    """Two-level category/finding tree for scan review."""

    selection_changed = Signal()

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self._all_findings: tuple[CleanupFinding, ...] = ()
        self._visible_findings: tuple[CleanupFinding, ...] = ()
        self._categories: tuple[_TreeCategory, ...] = ()
        self._selected_ids: set[str] = set()
        self._filter_text = ""

    def set_findings(self, findings: tuple[CleanupFinding, ...]) -> None:
        """Replace all findings and rebuild the visible category tree."""

        self.beginResetModel()
        self._all_findings = findings
        self._selected_ids = {
            finding.id
            for finding in findings
            if finding.selected_by_default and is_cleanable_finding(finding)
        }
        self._rebuild_visible()
        self.endResetModel()
        self.selection_changed.emit()

    def set_filter_text(self, query: str) -> None:
        """Apply a multi-keyword filter while preserving category parents."""

        self.beginResetModel()
        self._filter_text = query
        self._rebuild_visible()
        self.endResetModel()

    def remove_findings_by_id(self, finding_ids: frozenset[str]) -> None:
        """Remove findings from the review tree while preserving remaining selections."""

        if not finding_ids:
            return
        remaining = tuple(
            finding for finding in self._all_findings if finding.id not in finding_ids
        )
        if len(remaining) == len(self._all_findings):
            return
        self.beginResetModel()
        self._all_findings = remaining
        self._selected_ids.difference_update(finding_ids)
        valid_ids = frozenset(finding.id for finding in remaining)
        self._selected_ids.intersection_update(valid_ids)
        self._rebuild_visible()
        self.endResetModel()
        self.selection_changed.emit()

    def selected_findings(self) -> tuple[CleanupFinding, ...]:
        """Return selected cleanable findings in original scan order."""

        return tuple(
            finding
            for finding in self._all_findings
            if finding.id in self._selected_ids and is_cleanable_finding(finding)
        )

    def select_all_cleanable(self) -> None:
        """Select every cleanable finding."""

        self._selected_ids = {
            finding.id for finding in self._all_findings if is_cleanable_finding(finding)
        }
        self._emit_selection_changed()

    def clear_selection(self) -> None:
        """Clear all selected findings."""

        self._selected_ids.clear()
        self._emit_selection_changed()

    def finding_for_index(
        self,
        index: QModelIndex | QPersistentModelIndex,
    ) -> CleanupFinding | None:
        node = index.internalPointer() if index.isValid() else None
        return node if isinstance(node, CleanupFinding) else None

    def summary_for_index(
        self,
        index: QModelIndex | QPersistentModelIndex,
    ) -> CategorySummary | None:
        node = index.internalPointer() if index.isValid() else None
        return node.summary if isinstance(node, _TreeCategory) else None

    def index(  # noqa: N802
        self,
        row: int,
        column: int,
        parent: QModelIndex | QPersistentModelIndex | None = None,
    ) -> QModelIndex:
        parent_index = parent or QModelIndex()
        if not self.hasIndex(row, column, parent_index):
            return QModelIndex()
        if parent_index.isValid():
            parent_node = parent_index.internalPointer()
            if isinstance(parent_node, _TreeCategory):
                return self.createIndex(row, column, parent_node.findings[row])
            return QModelIndex()
        return self.createIndex(row, column, self._categories[row])

    def parent(self, index: QModelIndex | QPersistentModelIndex) -> QModelIndex:  # noqa: N802
        if not index.isValid():
            return QModelIndex()
        node = index.internalPointer()
        if not isinstance(node, CleanupFinding):
            return QModelIndex()
        for row, category in enumerate(self._categories):
            if node in category.findings:
                return self.createIndex(row, 0, category)
        return QModelIndex()

    def rowCount(  # noqa: N802
        self,
        parent: QModelIndex | QPersistentModelIndex | None = None,
    ) -> int:
        if parent is None or not parent.isValid():
            return len(self._categories)
        node = parent.internalPointer()
        if isinstance(node, _TreeCategory):
            return len(node.findings)
        return 0

    def columnCount(  # noqa: N802
        self,
        parent: QModelIndex | QPersistentModelIndex | None = None,
    ) -> int:
        return 1

    def data(
        self,
        index: QModelIndex | QPersistentModelIndex,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> object:
        if not index.isValid():
            return None
        node = index.internalPointer()
        if isinstance(node, _TreeCategory):
            return self._category_data(node, role)
        if isinstance(node, CleanupFinding):
            return self._finding_data(node, role)
        return None

    def setData(  # noqa: N802
        self,
        index: QModelIndex | QPersistentModelIndex,
        value: object,
        role: int = Qt.ItemDataRole.EditRole,
    ) -> bool:
        if not index.isValid() or role != Qt.ItemDataRole.CheckStateRole:
            return False
        node = index.internalPointer()
        checked = value == Qt.CheckState.Checked
        if isinstance(node, _TreeCategory):
            return self._set_category_checked(node, checked)
        if isinstance(node, CleanupFinding):
            return self._set_finding_checked(node, checked)
        return False

    def flags(self, index: QModelIndex | QPersistentModelIndex) -> Qt.ItemFlag:  # noqa: N802
        flags = super().flags(index)
        if not index.isValid():
            return flags
        node = index.internalPointer()
        if isinstance(node, _TreeCategory) and any(
            is_cleanable_finding(finding) for finding in node.findings
        ):
            return flags | Qt.ItemFlag.ItemIsUserCheckable
        if isinstance(node, CleanupFinding) and is_cleanable_finding(node):
            return flags | Qt.ItemFlag.ItemIsUserCheckable
        return flags

    def _category_data(self, category: _TreeCategory, role: int) -> object:
        if role == Qt.ItemDataRole.DisplayRole:
            return (
                f"{category.label}  {category.summary.total_count} 项  "
                f"{format_size(category.summary.total_size_bytes)}"
            )
        if role == Qt.ItemDataRole.CheckStateRole:
            return self._category_check_state(category)
        return None

    def _finding_data(self, finding: CleanupFinding, role: int) -> object:
        if role == Qt.ItemDataRole.DisplayRole:
            return (
                f"{finding.display_name} | {finding.safety.value} | "
                f"{format_size(finding.estimated_size_bytes or 0)} | {finding.location}"
            )
        if role == Qt.ItemDataRole.CheckStateRole and is_cleanable_finding(finding):
            return (
                Qt.CheckState.Checked
                if finding.id in self._selected_ids
                else Qt.CheckState.Unchecked
            )
        return None

    def _set_category_checked(self, category: _TreeCategory, checked: bool) -> bool:
        cleanable_ids = {
            finding.id for finding in category.findings if is_cleanable_finding(finding)
        }
        if not cleanable_ids:
            return False
        if checked:
            self._selected_ids.update(cleanable_ids)
        else:
            self._selected_ids.difference_update(cleanable_ids)
        self._emit_selection_changed()
        return True

    def _set_finding_checked(self, finding: CleanupFinding, checked: bool) -> bool:
        if not is_cleanable_finding(finding):
            return False
        if checked:
            self._selected_ids.add(finding.id)
        else:
            self._selected_ids.discard(finding.id)
        self._emit_selection_changed()
        return True

    def _rebuild_visible(self) -> None:
        self._visible_findings = filter_findings(self._all_findings, self._filter_text)
        summaries = {
            summary.category_id: summary
            for summary in build_category_summaries(
                self._visible_findings,
                selected_ids=frozenset(self._selected_ids),
            )
        }
        grouped: dict[str, list[CleanupFinding]] = {}
        category_order: list[str] = []
        for finding in self._visible_findings:
            if finding.category_id not in grouped:
                grouped[finding.category_id] = []
                category_order.append(finding.category_id)
            grouped[finding.category_id].append(finding)
        self._categories = tuple(
            _TreeCategory(
                category_id=category_id,
                label=category_label(category_id),
                findings=tuple(grouped[category_id]),
                summary=summaries[category_id],
            )
            for category_id in category_order
        )

    def _category_check_state(self, category: _TreeCategory) -> Qt.CheckState | None:
        cleanable = tuple(
            finding for finding in category.findings if is_cleanable_finding(finding)
        )
        if not cleanable:
            return None
        selected_count = sum(1 for finding in cleanable if finding.id in self._selected_ids)
        if selected_count == 0:
            return Qt.CheckState.Unchecked
        if selected_count == len(cleanable):
            return Qt.CheckState.Checked
        return Qt.CheckState.PartiallyChecked

    def _emit_selection_changed(self) -> None:
        if self.rowCount() > 0:
            self.dataChanged.emit(
                self.index(0, 0),
                self.index(self.rowCount() - 1, 0),
                [Qt.ItemDataRole.CheckStateRole],
            )
            for row, category in enumerate(self._categories):
                parent_index = self.index(row, 0)
                if category.findings:
                    self.dataChanged.emit(
                        self.index(0, 0, parent_index),
                        self.index(len(category.findings) - 1, 0, parent_index),
                        [Qt.ItemDataRole.CheckStateRole],
                    )
        self.selection_changed.emit()


class SummaryTableModel(QAbstractTableModel):
    """Table model for scan and selected category summaries."""

    SCAN_HEADERS = ("分类", "文件个数", "目录个数", "只读项数", "总项数", "预计大小")
    SELECTED_HEADERS = (
        "分类",
        "已选文件个数",
        "已选目录个数",
        "已选总项数",
        "已选预计释放大小",
    )

    def __init__(self, *, mode: str, parent: Any = None) -> None:
        super().__init__(parent)
        if mode not in {"scan", "selected"}:
            msg = "mode must be 'scan' or 'selected'"
            raise ValueError(msg)
        self.mode = mode
        self._summaries: tuple[CategorySummary, ...] = ()

    def set_summaries(self, summaries: tuple[CategorySummary, ...]) -> None:
        self.beginResetModel()
        self._summaries = summaries
        self.endResetModel()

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
        return len(self._headers)

    def data(
        self,
        index: QModelIndex | QPersistentModelIndex,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> object:
        if not index.isValid() or role != Qt.ItemDataRole.DisplayRole:
            return None
        summary = self._summaries[index.row()]
        values = (
            self._scan_values(summary)
            if self.mode == "scan"
            else self._selected_values(summary)
        )
        return values[index.column()]

    def headerData(  # noqa: N802
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> object:
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return self._headers[section]
        return None

    @property
    def _headers(self) -> tuple[str, ...]:
        return self.SCAN_HEADERS if self.mode == "scan" else self.SELECTED_HEADERS

    def _scan_values(self, summary: CategorySummary) -> tuple[str, ...]:
        return (
            summary.label,
            str(summary.file_count),
            str(summary.directory_count),
            str(summary.read_only_count),
            str(summary.total_count),
            format_size(summary.total_size_bytes),
        )

    def _selected_values(self, summary: CategorySummary) -> tuple[str, ...]:
        return (
            summary.label,
            str(summary.selected_file_count),
            str(summary.selected_directory_count),
            str(summary.selected_total_count),
            format_size(summary.selected_size_bytes),
        )


def _empty_summary() -> CategorySummary:
    return CategorySummary(category_id="", label="")


def _matches_terms(finding: CleanupFinding, terms: tuple[str, ...]) -> bool:
    haystack = " ".join(
        (
            finding.id,
            finding.display_name,
            finding.location,
            finding.category_id,
            category_label(finding.category_id),
            finding.safety.value,
            finding.recommendation,
            " ".join(finding.evidence),
        )
    ).casefold()
    return all(term in haystack for term in terms)
