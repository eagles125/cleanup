"""Main application window for the cleanup assistant."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import QMainWindow, QTabWidget

from cleanup_assistant.config.store import JsonStrategyStore
from cleanup_assistant.core.models import CleanupStrategy
from cleanup_assistant.ui.strategy_panel import StrategyPanel


class MainWindow(QMainWindow):
    """Top-level Qt window currently focused on strategy configuration."""

    def __init__(
        self,
        strategy: CleanupStrategy,
        *,
        save_strategy: Callable[[CleanupStrategy], None] | None = None,
        initial_status: str | None = None,
        parent: QMainWindow | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Windows 清理助手")
        self._save_strategy = save_strategy

        self.tabs = QTabWidget()
        self.strategy_panel = StrategyPanel(strategy)
        self.strategy_panel.save_button.clicked.connect(self.save_strategy)
        self.tabs.addTab(self.strategy_panel, "策略")
        self.setCentralWidget(self.tabs)
        if initial_status:
            self.statusBar().showMessage(initial_status)

    def save_strategy(self) -> bool:
        """Persist the currently edited strategy when a save callback is configured."""

        if self._save_strategy is None:
            self.statusBar().showMessage("当前没有配置策略保存位置。")
            return False
        try:
            self._save_strategy(self.strategy_panel.strategy())
        except (OSError, ValueError) as exc:
            self.statusBar().showMessage(f"策略保存失败：{exc}")
            return False
        self.statusBar().showMessage("策略已保存。")
        return True


def build_main_window(store: JsonStrategyStore) -> MainWindow:
    """Load the strategy and create the main window wired to the store."""

    report = store.load_with_report()
    return MainWindow(
        report.strategy,
        save_strategy=store.save,
        initial_status="；".join(report.warnings) if report.warnings else None,
    )
