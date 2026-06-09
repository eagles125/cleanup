"""JSON Lines persistence for structured run logs."""

from __future__ import annotations

import json
from collections import deque
from collections.abc import Iterable, Mapping
from dataclasses import asdict, is_dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any

from cleanup_assistant.core.models import RunLog, RunType


class JsonLinesLogStore:
    """Append and read cleanup run logs as JSON Lines."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def append(self, run_log: RunLog) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(to_jsonable(run_log), ensure_ascii=False, sort_keys=True))
            file.write("\n")

    def iter_logs(self) -> Iterable[Mapping[str, Any]]:
        if not self.path.exists():
            return
        with self.path.open(encoding="utf-8") as file:
            for line in file:
                stripped = line.strip()
                if stripped:
                    try:
                        entry = json.loads(stripped)
                    except json.JSONDecodeError:
                        continue
                    if isinstance(entry, Mapping):
                        yield entry

    def latest(self, *, limit: int) -> tuple[Mapping[str, Any], ...]:
        if limit <= 0:
            return ()
        return tuple(deque(self.iter_logs(), maxlen=limit))


def to_jsonable(value: Any) -> Any:
    """Convert domain values into JSON-serializable primitives."""

    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime):
        return value.isoformat()
    if is_dataclass(value) and not isinstance(value, type):
        return {key: to_jsonable(item) for key, item in asdict(value).items()}
    if isinstance(value, Mapping):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, tuple | list | frozenset | set):
        return [to_jsonable(item) for item in value]
    return value


def run_type_from_json(value: str) -> RunType:
    """Parse a run type from stored JSON."""

    return RunType(value)
