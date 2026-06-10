from __future__ import annotations

from datetime import UTC, datetime

from cleanup_assistant.core.models import CleanupFinding, FindingKind, SafetyLevel
from cleanup_assistant.ui.results_models import (
    build_category_summaries,
    category_label,
    filter_findings,
    format_size,
    is_cleanable_finding,
)

NOW = datetime(2026, 6, 10, 12, 0, tzinfo=UTC)


def finding(
    finding_id: str,
    *,
    category_id: str = "user_temp",
    kind: FindingKind = FindingKind.FILE,
    size: int | None = 100,
    safety: SafetyLevel = SafetyLevel.SAFE,
) -> CleanupFinding:
    return CleanupFinding(
        id=finding_id,
        category_id=category_id,
        kind=kind,
        display_name=finding_id,
        location=rf"C:\Fixture\{finding_id}",
        estimated_size_bytes=size,
        safety=safety,
        recommendation="Review before cleanup.",
        evidence=("Unit test fixture.",),
        selected_by_default=False,
        requires_elevation=False,
        last_modified=NOW,
    )


def test_category_summaries_count_files_directories_read_only_and_selected_size() -> None:
    findings = (
        finding("file-1", size=100),
        finding("file-2", size=None),
        finding("dir-1", kind=FindingKind.DIRECTORY, size=400),
        finding("browser-1", category_id="browser_cache", size=2048),
        finding(
            "registry-1",
            category_id="registry",
            kind=FindingKind.REGISTRY_KEY,
            size=None,
            safety=SafetyLevel.READ_ONLY,
        ),
    )

    summaries = {
        summary.category_id: summary
        for summary in build_category_summaries(
            findings,
            selected_ids=frozenset({"file-1", "dir-1", "browser-1", "registry-1"}),
        )
    }

    assert summaries["user_temp"].file_count == 2
    assert summaries["user_temp"].directory_count == 1
    assert summaries["user_temp"].read_only_count == 0
    assert summaries["user_temp"].total_count == 3
    assert summaries["user_temp"].total_size_bytes == 500
    assert summaries["user_temp"].selected_file_count == 1
    assert summaries["user_temp"].selected_directory_count == 1
    assert summaries["user_temp"].selected_total_count == 2
    assert summaries["user_temp"].selected_size_bytes == 500

    assert summaries["browser_cache"].file_count == 1
    assert summaries["browser_cache"].selected_file_count == 1
    assert summaries["browser_cache"].selected_size_bytes == 2048

    assert summaries["registry"].read_only_count == 1
    assert summaries["registry"].selected_total_count == 0
    assert summaries["registry"].selected_size_bytes == 0


def test_category_label_and_size_formatting_are_user_facing() -> None:
    assert category_label("user_temp") == "用户临时文件"
    assert category_label("unknown_category") == "unknown_category"
    assert format_size(0) == "0 B"
    assert format_size(512) == "512 B"
    assert format_size(1536) == "1.5 KB"
    assert format_size(2 * 1024 * 1024) == "2 MB"


def test_is_cleanable_finding_rejects_read_only_registry_items() -> None:
    assert is_cleanable_finding(finding("file")) is True
    assert is_cleanable_finding(finding("dir", kind=FindingKind.DIRECTORY)) is True
    assert (
        is_cleanable_finding(
            finding(
                "registry",
                category_id="registry",
                kind=FindingKind.REGISTRY_KEY,
                safety=SafetyLevel.READ_ONLY,
            )
        )
        is False
    )


def test_filter_findings_uses_multi_keyword_and_matching() -> None:
    findings = (
        finding(
            "chrome-cache",
            category_id="browser_cache",
            safety=SafetyLevel.REVIEW,
        ),
        finding(
            "user-temp",
            category_id="user_temp",
            safety=SafetyLevel.SAFE,
        ),
        finding(
            "registry",
            category_id="registry",
            kind=FindingKind.REGISTRY_KEY,
            safety=SafetyLevel.READ_ONLY,
        ),
    )

    assert tuple(item.id for item in filter_findings(findings, "")) == (
        "chrome-cache",
        "user-temp",
        "registry",
    )
    assert tuple(item.id for item in filter_findings(findings, "browser review")) == (
        "chrome-cache",
    )
    assert tuple(item.id for item in filter_findings(findings, "用户 临时")) == ("user-temp",)
    assert tuple(item.id for item in filter_findings(findings, "unit fixture")) == (
        "chrome-cache",
        "user-temp",
        "registry",
    )
    assert tuple(item.id for item in filter_findings(findings, "missing")) == ()
