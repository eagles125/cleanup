import collections
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from cleanup_assistant.core import logging_store
from cleanup_assistant.core.logging_store import JsonLinesLogStore


def test_iter_logs_skips_bad_json_lines(tmp_path: Path) -> None:
    log_path = tmp_path / "runs.jsonl"
    log_path.write_text(
        '\n{"run_id": "good-1"}\nnot-json\n{"run_id": "good-2"}\n',
        encoding="utf-8",
    )

    logs = tuple(JsonLinesLogStore(log_path).iter_logs())

    assert [log["run_id"] for log in logs] == ["good-1", "good-2"]


def test_latest_uses_bounded_deque(monkeypatch: Any, tmp_path: Path) -> None:
    seen_maxlen: list[int | None] = []

    def spy_deque(iterable: Iterable[object] = (), maxlen: int | None = None) -> collections.deque:
        seen_maxlen.append(maxlen)
        return collections.deque(iterable, maxlen=maxlen)

    monkeypatch.setattr(logging_store, "deque", spy_deque)
    log_path = tmp_path / "runs.jsonl"
    log_path.write_text(
        "\n".join(f'{{"run_id": "run-{index}"}}' for index in range(5)),
        encoding="utf-8",
    )

    latest = JsonLinesLogStore(log_path).latest(limit=2)

    assert seen_maxlen == [2]
    assert [log["run_id"] for log in latest] == ["run-3", "run-4"]
