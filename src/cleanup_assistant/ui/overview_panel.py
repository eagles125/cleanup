"""Modern overview dashboard for the main window."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from cleanup_assistant.ui.results_models import format_size


@dataclass(frozen=True, slots=True)
class OverviewSummary:
    """Aggregated result counts shown on the overview dashboard."""

    total_count: int = 0
    selected_count: int = 0
    review_count: int = 0
    read_only_count: int = 0
    total_size_bytes: int = 0
    selected_size_bytes: int = 0


class OverviewPanel(QWidget):
    """Dashboard landing page with scan status and primary actions."""

    start_scan_requested = Signal()
    review_results_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("overviewPanel")

        self.title_label = QLabel("概览")
        self.title_label.setObjectName("overviewTitleLabel")
        self.subtitle_label = QLabel("先扫描、再确认、后清理；所有结果都会写入日志。")
        self.subtitle_label.setObjectName("overviewSubtitleLabel")

        self.total_size_label = QLabel("0 B")
        self.total_size_label.setObjectName("overviewTotalSizeLabel")
        self.total_size_caption = QLabel("预计可清理空间")
        self.total_size_caption.setObjectName("overviewTotalSizeCaption")

        self.total_count_label = QLabel("0")
        self.total_count_label.setObjectName("overviewTotalCountLabel")
        self.selected_count_label = QLabel("0")
        self.selected_count_label.setObjectName("overviewSelectedCountLabel")
        self.review_count_label = QLabel("0")
        self.review_count_label.setObjectName("overviewReviewCountLabel")
        self.read_only_count_label = QLabel("0")
        self.read_only_count_label.setObjectName("overviewReadOnlyCountLabel")

        self.start_scan_button = QPushButton("开始扫描")
        self.start_scan_button.setObjectName("overviewStartScanButton")
        self.start_scan_button.clicked.connect(self.start_scan_requested)
        self.review_results_button = QPushButton("查看结果并清理")
        self.review_results_button.setObjectName("overviewReviewResultsButton")
        self.review_results_button.clicked.connect(self.review_results_requested)

        self.category_summary_label = QLabel("暂无扫描结果。")
        self.category_summary_label.setObjectName("overviewCategorySummaryLabel")
        self.selected_summary_label = QLabel("已选 0 项，预计释放 0 B。")
        self.selected_summary_label.setObjectName("overviewSelectedSummaryLabel")
        self.recent_log_label = QLabel("暂无日志。")
        self.recent_log_label.setObjectName("overviewRecentLogLabel")
        self.recent_log_label.setWordWrap(True)

        self._build_layout()

    def set_summary(self, summary: OverviewSummary) -> None:
        """Refresh dashboard metrics from scan result state."""

        self.total_size_label.setText(format_size(summary.total_size_bytes))
        self.total_count_label.setText(str(summary.total_count))
        self.selected_count_label.setText(str(summary.selected_count))
        self.review_count_label.setText(str(summary.review_count))
        self.read_only_count_label.setText(str(summary.read_only_count))
        self.category_summary_label.setText(
            f"发现 {summary.total_count} 项，"
            f"其中 {summary.review_count} 项需要复核，"
            f"{summary.read_only_count} 项为只读。"
        )
        self.selected_summary_label.setText(
            f"已选 {summary.selected_count} 项，"
            f"预计释放 {format_size(summary.selected_size_bytes)}。"
        )

    def set_recent_log_text(self, text: str) -> None:
        """Update the recent log summary text."""

        self.recent_log_label.setText(text or "暂无日志。")

    def _build_layout(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(16)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.addWidget(self.title_label)
        title_box.addWidget(self.subtitle_label)
        header.addLayout(title_box, 1)
        root.addLayout(header)

        hero = QFrame()
        hero.setObjectName("overviewHeroCard")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(20, 18, 20, 18)
        hero_layout.setSpacing(18)

        metric_box = QVBoxLayout()
        metric_box.addWidget(self.total_size_label)
        metric_box.addWidget(self.total_size_caption)
        metric_grid = QGridLayout()
        metric_grid.setSpacing(10)
        metric_grid.addWidget(self._metric_card("发现项", self.total_count_label), 0, 0)
        metric_grid.addWidget(self._metric_card("已选项", self.selected_count_label), 0, 1)
        metric_grid.addWidget(self._metric_card("需复核", self.review_count_label), 0, 2)
        metric_grid.addWidget(self._metric_card("只读项", self.read_only_count_label), 0, 3)
        metric_box.addLayout(metric_grid)
        hero_layout.addLayout(metric_box, 1)

        action_box = QVBoxLayout()
        action_box.addStretch(1)
        action_box.addWidget(self.start_scan_button)
        action_box.addWidget(self.review_results_button)
        action_box.addStretch(1)
        hero_layout.addLayout(action_box)
        root.addWidget(hero)

        lower = QHBoxLayout()
        lower.setSpacing(16)
        lower.addWidget(self._info_card("分类结果", self.category_summary_label), 2)
        side_cards = QVBoxLayout()
        side_cards.addWidget(self._info_card("已选汇总", self.selected_summary_label))
        side_cards.addWidget(self._info_card("最近记录", self.recent_log_label))
        lower.addLayout(side_cards, 1)
        root.addLayout(lower, 1)

    def _metric_card(self, title: str, value_label: QLabel) -> QFrame:
        card = QFrame()
        card.setObjectName("overviewMetricCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 10, 12, 10)
        label = QLabel(title)
        label.setObjectName("overviewMetricTitle")
        layout.addWidget(value_label)
        layout.addWidget(label)
        return card

    def _info_card(self, title: str, content: QLabel) -> QFrame:
        card = QFrame()
        card.setObjectName("overviewInfoCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 12)
        title_label = QLabel(title)
        title_label.setObjectName("overviewInfoTitle")
        layout.addWidget(title_label)
        layout.addWidget(content)
        layout.addStretch(1)
        return card
