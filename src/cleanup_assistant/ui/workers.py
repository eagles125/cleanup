"""Qt worker helpers shared by scan and cleanup UI workflows."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from threading import Event
from typing import Any, TypeVar

try:
    from PySide6.QtCore import QObject, Signal
except ImportError:  # pragma: no cover - keeps core imports usable without Qt installed.
    QObject = object  # type: ignore[assignment,misc]

    class Signal:  # type: ignore[no-redef]
        def __init__(self, *args: object) -> None:
            self._subscribers: list[object] = []

        def emit(self, *args: object) -> None:
            return None


T = TypeVar("T")


@dataclass(slots=True)
class CancellationToken:
    """Thread-safe cancellation token for worker loops."""

    _event: Event = field(default_factory=Event)

    def cancel(self) -> None:
        self._event.set()

    def is_cancelled(self) -> bool:
        return self._event.is_set()


class WorkerSignals(QObject):
    """Generic worker signal bundle."""

    progress = Signal(int)
    batch = Signal(tuple)
    message = Signal(str)
    error = Signal(str)
    finished = Signal()


class BatchEmitter[T]:
    """Emit iterable items in fixed-size batches."""

    def __init__(self, signal: Any, *, batch_size: int = 100) -> None:
        if batch_size <= 0:
            msg = "batch_size must be > 0"
            raise ValueError(msg)
        self._signal = signal
        self._batch_size = batch_size
        self._buffer: list[T] = []

    def add(self, item: T) -> None:
        self._buffer.append(item)
        if len(self._buffer) >= self._batch_size:
            self.flush()

    def extend(self, items: Iterable[T]) -> None:
        for item in items:
            self.add(item)

    def flush(self) -> None:
        if not self._buffer:
            return
        batch = tuple(self._buffer)
        self._buffer.clear()
        self._signal.emit(batch)
