"""Qt style sheet for the modern desktop shell."""

from __future__ import annotations


def modern_theme_qss() -> str:
    """Return the application QSS used by the modern main window."""

    return """
    QMainWindow {
        background: transparent;
    }
    QWidget#modernRoot {
        background: transparent;
    }
    QFrame#modernWindowFrame {
        background: #eef3f9;
        border: 1px solid #d9e4f2;
        border-radius: 16px;
    }
    QWidget#windowTitleBar {
        background: #eef3f9;
        border-top-left-radius: 16px;
        border-top-right-radius: 16px;
    }
    QLabel#windowTitleLabel {
        color: #172033;
        font-size: 14px;
        font-weight: 700;
    }
    QPushButton#minimizeWindowButton,
    QPushButton#maximizeWindowButton,
    QPushButton#closeWindowButton {
        color: #475569;
        background: transparent;
        border: none;
        border-radius: 8px;
        font-size: 16px;
        font-weight: 700;
        padding: 0;
    }
    QPushButton#minimizeWindowButton:hover,
    QPushButton#maximizeWindowButton:hover {
        background: #dbe7f6;
        color: #0f172a;
    }
    QPushButton#closeWindowButton:hover {
        background: #ef4444;
        color: #ffffff;
    }
    QWidget#modernBody {
        background: transparent;
    }
    QFrame#modernSidebar {
        background: #101828;
        border: none;
        border-bottom-left-radius: 16px;
    }
    QLabel#brandTitleLabel {
        color: #f8fafc;
        font-size: 16px;
        font-weight: 700;
    }
    QLabel#sidebarStatusLabel {
        color: #dbe6f6;
        background: rgba(255, 255, 255, 0.08);
        border-radius: 12px;
        padding: 12px;
    }
    QPushButton#overviewNavButton,
    QPushButton#resultsNavButton,
    QPushButton#strategyNavButton,
    QPushButton#logNavButton {
        color: #b7c4d7;
        background: transparent;
        border: none;
        border-radius: 10px;
        padding: 10px 12px;
        text-align: left;
        font-size: 14px;
    }
    QPushButton#overviewNavButton:checked,
    QPushButton#resultsNavButton:checked,
    QPushButton#strategyNavButton:checked,
    QPushButton#logNavButton:checked {
        color: #ffffff;
        background: #2563eb;
    }
    QWidget#modernContent {
        background: #eef3f9;
    }
    QLabel#overviewTitleLabel {
        color: #121a2b;
        font-size: 24px;
        font-weight: 800;
    }
    QLabel#overviewSubtitleLabel,
    QLabel#overviewTotalSizeCaption,
    QLabel#overviewCategorySummaryLabel,
    QLabel#overviewSelectedSummaryLabel,
    QLabel#overviewRecentLogLabel,
    QLabel#overviewMetricTitle {
        color: #64748b;
        font-size: 13px;
    }
    QFrame#overviewHeroCard,
    QFrame#overviewInfoCard,
    QFrame#overviewMetricCard {
        background: #ffffff;
        border: 1px solid #dfe8f4;
        border-radius: 14px;
    }
    QFrame#overviewHeroCard {
        background: #f8fbff;
    }
    QLabel#overviewTotalSizeLabel {
        color: #0f172a;
        font-size: 38px;
        font-weight: 800;
    }
    QLabel#overviewTotalCountLabel,
    QLabel#overviewSelectedCountLabel,
    QLabel#overviewReviewCountLabel,
    QLabel#overviewReadOnlyCountLabel {
        color: #111827;
        font-size: 20px;
        font-weight: 700;
    }
    QLabel#overviewInfoTitle {
        color: #172033;
        font-size: 15px;
        font-weight: 700;
    }
    QPushButton#overviewStartScanButton {
        color: #ffffff;
        background: #18a874;
        border: none;
        border-radius: 18px;
        min-width: 132px;
        min-height: 44px;
        font-size: 15px;
        font-weight: 700;
    }
    QPushButton#overviewReviewResultsButton,
    QPushButton#runCleanupButton,
    QPushButton#startScanButton {
        color: #ffffff;
        background: #2563eb;
        border: none;
        border-radius: 10px;
        min-height: 34px;
        padding: 6px 14px;
        font-weight: 700;
    }
    QPushButton#overviewReviewResultsButton {
        border-radius: 18px;
        min-width: 132px;
        min-height: 40px;
        background: #2563eb;
    }
    QPushButton#startScanButton {
        background: #18a874;
    }
    QPushButton {
        border-radius: 8px;
        padding: 6px 10px;
    }
    QLineEdit,
    QComboBox,
    QSpinBox {
        background: #ffffff;
        border: 1px solid #d8e2f0;
        border-radius: 8px;
        padding: 5px 8px;
    }
    QTreeView,
    QTableView {
        background: #ffffff;
        alternate-background-color: #f8fbff;
        border: 1px solid #dfe8f4;
        border-radius: 10px;
        selection-background-color: #dbeafe;
        selection-color: #0f172a;
    }
    QGroupBox {
        background: #ffffff;
        border: 1px solid #dfe8f4;
        border-radius: 12px;
        margin-top: 10px;
        padding: 12px;
        font-weight: 700;
    }
    QGroupBox::title {
        subcontrol-origin: margin;
        left: 12px;
        padding: 0 4px;
    }
    """
