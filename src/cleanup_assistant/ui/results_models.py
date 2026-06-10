"""Models and helpers for categorized scan result review."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from cleanup_assistant.core.models import CleanupFinding, FindingKind, SafetyLevel

CATEGORY_LABELS = {
    "windows_temp": "Windows 临时文件",
    "user_temp": "用户临时文件",
    "browser_cache": "浏览器缓存",
    "app_cache": "应用缓存",
    "logs": "日志文件",
    "crash_dumps": "崩溃转储",
    "update_leftovers": "更新残留",
    "installer_cache": "安装器缓存",
    "thumbnails": "缩略图缓存",
    "recycle_bin": "回收站",
    "registry": "注册表扫描",
}


@dataclass(slots=True)
class CategorySummary:
    """Aggregated scan and selection counts for one category."""

    category_id: str
    label: str
    file_count: int = 0
    directory_count: int = 0
    read_only_count: int = 0
    total_count: int = 0
    total_size_bytes: int = 0
    selected_file_count: int = 0
    selected_directory_count: int = 0
    selected_total_count: int = 0
    selected_size_bytes: int = 0


def category_label(category_id: str) -> str:
    """Return a user-facing category label."""

    return CATEGORY_LABELS.get(category_id, category_id)


def format_size(bytes_value: int) -> str:
    """Format byte counts for compact UI display."""

    value = float(bytes_value)
    units = ("B", "KB", "MB", "GB", "TB")
    unit = units[0]
    for unit in units:
        if value < 1024 or unit == units[-1]:
            break
        value /= 1024
    if unit == "B" or value.is_integer():
        return f"{int(value)} {unit}"
    return f"{value:.1f} {unit}"


def is_cleanable_finding(finding: CleanupFinding) -> bool:
    """Return whether a finding can be selected for cleanup."""

    return finding.safety is not SafetyLevel.READ_ONLY and finding.kind in (
        FindingKind.FILE,
        FindingKind.DIRECTORY,
        FindingKind.RECYCLE_BIN_ITEM,
    )


def build_category_summaries(
    findings: tuple[CleanupFinding, ...],
    *,
    selected_ids: frozenset[str],
) -> tuple[CategorySummary, ...]:
    """Build per-category scan and selected summaries."""

    summaries: defaultdict[str, CategorySummary] = defaultdict(_empty_summary)
    category_order: list[str] = []

    for finding in findings:
        if finding.category_id not in summaries:
            category_order.append(finding.category_id)
            summaries[finding.category_id] = CategorySummary(
                category_id=finding.category_id,
                label=category_label(finding.category_id),
            )
        summary = summaries[finding.category_id]
        size = finding.estimated_size_bytes or 0
        summary.total_count += 1
        summary.total_size_bytes += size

        if finding.kind is FindingKind.DIRECTORY:
            summary.directory_count += 1
        elif finding.safety is SafetyLevel.READ_ONLY or finding.kind is FindingKind.REGISTRY_KEY:
            summary.read_only_count += 1
        else:
            summary.file_count += 1

        if finding.id in selected_ids and is_cleanable_finding(finding):
            summary.selected_total_count += 1
            summary.selected_size_bytes += size
            if finding.kind is FindingKind.DIRECTORY:
                summary.selected_directory_count += 1
            else:
                summary.selected_file_count += 1

    return tuple(summaries[category_id] for category_id in category_order)


def filter_findings(
    findings: tuple[CleanupFinding, ...],
    query: str,
) -> tuple[CleanupFinding, ...]:
    """Filter findings by multi-keyword AND matching across user-facing fields."""

    terms = tuple(term.casefold() for term in query.split() if term.strip())
    if not terms:
        return findings
    return tuple(finding for finding in findings if _matches_terms(finding, terms))


def _empty_summary() -> CategorySummary:
    return CategorySummary(category_id="", label="")


def _matches_terms(finding: CleanupFinding, terms: tuple[str, ...]) -> bool:
    haystack = " ".join(
        (
            finding.id,
            finding.display_name,
            finding.location,
            finding.category_id,
            category_label(finding.category_id),
            finding.safety.value,
            finding.recommendation,
            " ".join(finding.evidence),
        )
    ).casefold()
    return all(term in haystack for term in terms)
