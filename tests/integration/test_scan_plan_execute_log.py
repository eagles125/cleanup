from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from cleanup_assistant.core.executor import CleanupExecutor
from cleanup_assistant.core.logging_store import JsonLinesLogStore
from cleanup_assistant.core.models import (
    CleanupFinding,
    CleanupStrategy,
    FindingKind,
    RunType,
    SafetyLevel,
)
from cleanup_assistant.core.planner import create_cleanup_plan

pytestmark = pytest.mark.integration

NOW = datetime(2026, 6, 10, 9, 0, tzinfo=UTC)


def make_strategy() -> CleanupStrategy:
    return CleanupStrategy(
        version=1,
        enabled_categories=frozenset({"user_temp", "registry"}),
        default_selected_categories=frozenset({"user_temp"}),
        maximum_default_safety=SafetyLevel.CAUTION,
        skip_recent_hours=24,
        preview_only=False,
        include_third_party=True,
        include_registry_scan=True,
    )


def make_finding(
    finding_id: str,
    location: Path | str,
    *,
    category_id: str = "user_temp",
    kind: FindingKind = FindingKind.FILE,
    safety: SafetyLevel = SafetyLevel.SAFE,
    selected_by_default: bool = True,
    estimated_size_bytes: int = 128,
) -> CleanupFinding:
    path = Path(location) if not isinstance(location, Path) else location
    display_name = path.name if kind is not FindingKind.REGISTRY_KEY else finding_id
    return CleanupFinding(
        id=finding_id,
        category_id=category_id,
        kind=kind,
        display_name=display_name,
        location=str(location),
        estimated_size_bytes=estimated_size_bytes,
        safety=safety,
        recommendation="Delete after confirmation.",
        evidence=("US3 integration fixture.",),
        selected_by_default=selected_by_default,
        requires_elevation=False,
        last_modified=NOW - timedelta(hours=48),
    )


def test_scan_plan_execute_log_removes_only_confirmed_file_findings(tmp_path: Path) -> None:
    cleanup_root = tmp_path / "Users" / "Ada" / "AppData" / "Local" / "Temp"
    cleanup_root.mkdir(parents=True)
    approved_file = cleanup_root / "approved.tmp"
    skipped_file = cleanup_root / "skipped.tmp"
    approved_file.write_bytes(b"a" * 128)
    skipped_file.write_bytes(b"b" * 64)

    approved_finding = make_finding("approved", approved_file, estimated_size_bytes=128)
    make_finding("skipped", skipped_file, selected_by_default=False, estimated_size_bytes=64)
    registry_finding = make_finding(
        "registry",
        r"HKCU\Software\CleanupAssistantFixture",
        category_id="registry",
        kind=FindingKind.REGISTRY_KEY,
        safety=SafetyLevel.READ_ONLY,
        selected_by_default=False,
        estimated_size_bytes=0,
    )

    plan = create_cleanup_plan(
        (approved_finding,),
        strategy=make_strategy(),
        confirmed=True,
        now=NOW,
    )
    report = CleanupExecutor(clock=lambda: NOW).execute(plan)
    log_store = JsonLinesLogStore(tmp_path / "logs" / "runs.jsonl")
    log_store.append(report.run_log)
    logs = log_store.latest(limit=1)

    assert approved_file.exists() is False
    assert skipped_file.exists() is True
    assert registry_finding.location.startswith("HKCU\\")
    assert report.results[0].finding_id == "approved"
    assert report.run_log.run_type is RunType.CLEANUP
    assert report.run_log.totals["status"] == {"completed": 1}
    assert report.run_log.totals["bytes_freed"] == 128
    assert logs[0]["run_type"] == "cleanup"
    assert logs[0]["events"][0]["finding_id"] == "approved"
