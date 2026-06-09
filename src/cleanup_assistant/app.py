"""Application entry point."""

from __future__ import annotations

import sys
from collections.abc import Sequence

from PySide6.QtWidgets import QApplication

from cleanup_assistant.config.store import JsonStrategyStore
from cleanup_assistant.core.paths import config_file_path
from cleanup_assistant.ui.main_window import build_main_window


def main(argv: Sequence[str] | None = None) -> int:
    """Run the Qt application with persisted strategy loading and saving."""

    app = QApplication(list(argv) if argv is not None else sys.argv)
    store = JsonStrategyStore(config_file_path())
    window = build_main_window(store)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
