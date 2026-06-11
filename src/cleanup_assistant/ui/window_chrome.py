"""Custom frameless window chrome helpers."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

HTCLIENT = 1
HTCAPTION = 2
HTLEFT = 10
HTRIGHT = 11
HTTOP = 12
HTTOPLEFT = 13
HTTOPRIGHT = 14
HTBOTTOM = 15
HTBOTTOMLEFT = 16
HTBOTTOMRIGHT = 17

WM_NCHITTEST = 0x0084


def hit_test_resize_border(
    x: int,
    y: int,
    width: int,
    height: int,
    margin: int,
) -> int:
    """Map a window-local point to a Windows non-client hit-test code."""

    on_left = x < margin
    on_right = x >= width - margin
    on_top = y < margin
    on_bottom = y >= height - margin

    if on_top and on_left:
        return HTTOPLEFT
    if on_top and on_right:
        return HTTOPRIGHT
    if on_bottom and on_left:
        return HTBOTTOMLEFT
    if on_bottom and on_right:
        return HTBOTTOMRIGHT
    if on_left:
        return HTLEFT
    if on_right:
        return HTRIGHT
    if on_top:
        return HTTOP
    if on_bottom:
        return HTBOTTOM
    return HTCLIENT


class WindowTitleBar(QWidget):
    """Application-drawn title bar for a frameless window."""

    minimize_requested = Signal()
    maximize_restore_requested = Signal()
    close_requested = Signal()

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("windowTitleBar")
        self.setFixedHeight(46)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("windowTitleLabel")

        self.minimize_button = QPushButton("−")
        self.minimize_button.setObjectName("minimizeWindowButton")
        self.maximize_button = QPushButton("□")
        self.maximize_button.setObjectName("maximizeWindowButton")
        self.close_button = QPushButton("×")
        self.close_button.setObjectName("closeWindowButton")

        for button in (
            self.minimize_button,
            self.maximize_button,
            self.close_button,
        ):
            button.setFixedSize(36, 30)

        self.minimize_button.clicked.connect(self.minimize_requested)
        self.maximize_button.clicked.connect(self.maximize_restore_requested)
        self.close_button.clicked.connect(self.close_requested)
        self._build_layout()

    def set_maximized(self, maximized: bool) -> None:
        """Update restore/maximize glyph."""

        self.maximize_button.setText("❐" if maximized else "□")

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.maximize_restore_requested.emit()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            window = self.window()
            if hasattr(window, "windowHandle") and window.windowHandle() is not None:
                window.windowHandle().startSystemMove()
                event.accept()
                return
        super().mousePressEvent(event)

    def _build_layout(self) -> None:
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 8, 12, 8)
        layout.setSpacing(8)
        layout.addWidget(self.title_label)
        layout.addStretch(1)
        layout.addWidget(self.minimize_button)
        layout.addWidget(self.maximize_button)
        layout.addWidget(self.close_button)
