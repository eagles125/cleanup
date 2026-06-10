from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox, QPushButton
from pytestqt.qtbot import QtBot

from cleanup_assistant.core.executor import CleanupExecutionReport
from cleanup_assistant.core.models import (
    CleanupFinding,
    CleanupStrategy,
    ExecutionResult,
    ExecutionStatus,
    FindingKind,
    RunLog,
    RunType,
    SafetyLevel,
)
from cleanup_assistant.ui.main_window import MainWindow

pytestmark = pytest.mark.ui

NOW = datetime(2026, 6, 10, 9, 0, tzinfo=UTC)


def default_strategy(*, preview_only: bool = False) -> CleanupStrategy:
    return CleanupStrategy(
        version=1,
        enabled_categories=frozenset({"user_temp", "registry"}),
        default_selected_categories=frozenset({"user_temp"}),
        maximum_default_safety=SafetyLevel.CAUTION,
        skip_recent_hours=24,
        preview_only=preview_only,
        include_third_party=True,
        include_registry_scan=True,
    )


def make_finding(
    finding_id: str,
    *,
    kind: FindingKind = FindingKind.FILE,
    safety: SafetyLevel = SafetyLevel.SAFE,
    selected_by_default: bool = True,
    location: str = r"C:\Users\Ada\AppData\Local\Temp\cache.tmp",
) -> CleanupFinding:
    return CleanupFinding(
        id=finding_id,
        category_id="user_temp" if kind is not FindingKind.REGISTRY_KEY else "registry",
        kind=kind,
        display_name=Path(location).name if kind is not FindingKind.REGISTRY_KEY else finding_id,
        location=location,
        estimated_size_bytes=256,
        safety=safety,
        recommendation="Delete after confirmation.",
        evidence=("US3 UI fixture.",),
        selected_by_default=selected_by_default,
        requires_elevation=False,
        last_modified=NOW,
    )


class FakeScanWorker:
    def __init__(self, batch: tuple[CleanupFinding, ...]) -> None:
        self._batch = batch

    def cancel(self) -> None:
        return None

    def scan_batches(self) -> tuple[tuple[CleanupFinding, ...], ...]:
        return (self._batch,)


def make_cleanup_report(
    results: tuple[ExecutionResult, ...],
) -> CleanupExecutionReport:
    completed_bytes = sum(
        result.bytes_freed or 0
        for result in results
        if result.status is ExecutionStatus.COMPLETED
    )
    status_counts: dict[str, int] = {}
    for result in results:
        status_counts[result.status.value] = status_counts.get(result.status.value, 0) + 1
    return CleanupExecutionReport(
        results=results,
        run_log=RunLog(
            run_id="run-ui-fixture",
            run_type=RunType.CLEANUP,
            started_at=NOW,
            finished_at=NOW,
            strategy_summary={"preview_only": False},
            totals={
                "status": status_counts,
                "bytes_freed": completed_bytes,
            },
            events=(),
        ),
    )


def test_main_window_requires_confirmation_before_cleanup(
    monkeypatch: pytest.MonkeyPatch,
    qtbot: QtBot,
) -> None:
    executed: list[tuple[str, ...]] = []

    def worker_factory(_strategy: CleanupStrategy) -> FakeScanWorker:
        return FakeScanWorker((make_finding("approved"),))

    def fake_confirm(*_args: object, **_kwargs: object) -> QMessageBox.StandardButton:
        return QMessageBox.StandardButton.Cancel

    monkeypatch.setattr(QMessageBox, "question", fake_confirm)

    window = MainWindow(
        default_strategy(),
        scan_worker_factory=worker_factory,
        cleanup_runner=lambda findings, strategy: executed.append(
            tuple(finding.id for finding in findings)
        ),
    )
    qtbot.addWidget(window)

    start_scan = window.findChild(QPushButton, "startScanButton")
    run_cleanup = window.findChild(QPushButton, "runCleanupButton")

    assert start_scan is not None
    assert run_cleanup is not None

    qtbot.mouseClick(start_scan, Qt.MouseButton.LeftButton)
    qtbot.mouseClick(run_cleanup, Qt.MouseButton.LeftButton)

    assert executed == []
    assert "已取消" in window.statusBar().currentMessage()


def test_main_window_explains_preview_only_mode_before_cleanup_confirmation(
    monkeypatch: pytest.MonkeyPatch,
    qtbot: QtBot,
) -> None:
    executed: list[tuple[str, ...]] = []
    information_messages: list[tuple[str, str]] = []

    def worker_factory(_strategy: CleanupStrategy) -> FakeScanWorker:
        return FakeScanWorker((make_finding("preview-only"),))

    def unexpected_confirm(*_args: object, **_kwargs: object) -> QMessageBox.StandardButton:
        raise AssertionError("preview-only mode must be handled before cleanup confirmation")

    def fake_information(
        _parent: object,
        title: str,
        message: str,
    ) -> QMessageBox.StandardButton:
        information_messages.append((title, message))
        return QMessageBox.StandardButton.Ok

    monkeypatch.setattr(QMessageBox, "question", unexpected_confirm)
    monkeypatch.setattr(QMessageBox, "information", fake_information)

    window = MainWindow(
        default_strategy(preview_only=True),
        scan_worker_factory=worker_factory,
        cleanup_runner=lambda selected, strategy: executed.append(
            tuple(finding.id for finding in selected)
        ),
    )
    qtbot.addWidget(window)

    start_scan = window.findChild(QPushButton, "startScanButton")
    run_cleanup = window.findChild(QPushButton, "runCleanupButton")

    assert start_scan is not None
    assert run_cleanup is not None

    qtbot.mouseClick(start_scan, Qt.MouseButton.LeftButton)
    qtbot.mouseClick(run_cleanup, Qt.MouseButton.LeftButton)

    assert executed == []
    assert information_messages == [
        (
            "仅预览模式",
            "当前处于仅预览模式。请在“策略”页取消勾选“仅预览，不执行清理”后再执行清理。",
        )
    ]
    assert "仅预览模式" in window.statusBar().currentMessage()


def test_main_window_executes_only_selected_cleanable_findings_after_confirmation(
    monkeypatch: pytest.MonkeyPatch,
    qtbot: QtBot,
) -> None:
    executed: list[tuple[str, ...]] = []

    findings = (
        make_finding("approved"),
        make_finding(
            "registry",
            kind=FindingKind.REGISTRY_KEY,
            safety=SafetyLevel.READ_ONLY,
            selected_by_default=False,
            location=r"HKCU\Software\CleanupAssistantFixture",
        ),
    )

    def worker_factory(_strategy: CleanupStrategy) -> FakeScanWorker:
        return FakeScanWorker(findings)

    def fake_confirm(*_args: object, **_kwargs: object) -> int:
        return QMessageBox.StandardButton.Yes.value

    monkeypatch.setattr(QMessageBox, "question", fake_confirm)

    window = MainWindow(
        default_strategy(),
        scan_worker_factory=worker_factory,
        cleanup_runner=lambda selected, strategy: executed.append(
            tuple(finding.id for finding in selected)
        ),
    )
    qtbot.addWidget(window)

    start_scan = window.findChild(QPushButton, "startScanButton")
    run_cleanup = window.findChild(QPushButton, "runCleanupButton")

    assert start_scan is not None
    assert run_cleanup is not None

    qtbot.mouseClick(start_scan, Qt.MouseButton.LeftButton)
    qtbot.mouseClick(run_cleanup, Qt.MouseButton.LeftButton)

    assert executed == [("approved",)]
    assert "已提交" in window.statusBar().currentMessage()


def test_main_window_removes_completed_findings_after_cleanup_report(
    monkeypatch: pytest.MonkeyPatch,
    qtbot: QtBot,
) -> None:
    findings = (
        make_finding("completed"),
        make_finding("failed", location=r"C:\Users\Ada\AppData\Local\Temp\locked.tmp"),
    )

    def worker_factory(_strategy: CleanupStrategy) -> FakeScanWorker:
        return FakeScanWorker(findings)

    def fake_confirm(*_args: object, **_kwargs: object) -> QMessageBox.StandardButton:
        return QMessageBox.StandardButton.Yes

    def cleanup_runner(
        _selected: tuple[CleanupFinding, ...],
        _strategy: CleanupStrategy,
    ) -> CleanupExecutionReport:
        return make_cleanup_report(
            (
                ExecutionResult(
                    finding_id="completed",
                    status=ExecutionStatus.COMPLETED,
                    bytes_freed=256,
                    message="Deleted.",
                ),
                ExecutionResult(
                    finding_id="failed",
                    status=ExecutionStatus.FAILED,
                    bytes_freed=0,
                    message="Permission denied.",
                    error_code="permission_denied",
                ),
            )
        )

    monkeypatch.setattr(QMessageBox, "question", fake_confirm)

    window = MainWindow(
        default_strategy(),
        scan_worker_factory=worker_factory,
        cleanup_runner=cleanup_runner,
    )
    qtbot.addWidget(window)

    start_scan = window.findChild(QPushButton, "startScanButton")
    run_cleanup = window.findChild(QPushButton, "runCleanupButton")

    assert start_scan is not None
    assert run_cleanup is not None

    qtbot.mouseClick(start_scan, Qt.MouseButton.LeftButton)
    assert tuple(finding.id for finding in window.results_panel.selected_findings()) == (
        "completed",
        "failed",
    )

    qtbot.mouseClick(run_cleanup, Qt.MouseButton.LeftButton)

    assert tuple(finding.id for finding in window.results_panel.selected_findings()) == ("failed",)
    assert "总计 1" in window.results_panel.selection_summary_label.text()
    assert "完成 1 项，失败 1 项" in window.statusBar().currentMessage()
