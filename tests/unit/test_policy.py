from datetime import UTC, datetime, timedelta

from cleanup_assistant.core.models import (
    CleanupFinding,
    CleanupStrategy,
    FindingKind,
    SafetyLevel,
)
from cleanup_assistant.core.policy import filter_scan_findings

NOW = datetime(2026, 6, 9, 12, 0, tzinfo=UTC)


def make_strategy(
    *,
    enabled_categories: frozenset[str] = frozenset({"windows_temp", "registry"}),
    default_selected_categories: frozenset[str] = frozenset({"windows_temp", "registry"}),
    include_registry_scan: bool = True,
    excluded_paths: frozenset[str] = frozenset(),
) -> CleanupStrategy:
    return CleanupStrategy(
        version=1,
        enabled_categories=enabled_categories,
        default_selected_categories=default_selected_categories,
        maximum_default_safety=SafetyLevel.CAUTION,
        skip_recent_hours=24,
        preview_only=False,
        include_third_party=True,
        include_registry_scan=include_registry_scan,
        excluded_paths=excluded_paths,
    )


def make_finding(
    finding_id: str,
    *,
    category_id: str = "windows_temp",
    safety: SafetyLevel = SafetyLevel.SAFE,
    kind: FindingKind = FindingKind.FILE,
    location: str = r"C:\Windows\Temp\candidate.tmp",
    last_modified: datetime | None = None,
) -> CleanupFinding:
    return CleanupFinding(
        id=finding_id,
        category_id=category_id,
        kind=kind,
        display_name=finding_id,
        location=location,
        estimated_size_bytes=128,
        safety=safety,
        recommendation="Delete only after confirmation.",
        evidence=("Policy test fixture.",),
        selected_by_default=False,
        requires_elevation=False,
        last_modified=last_modified or (NOW - timedelta(hours=48)),
    )


def test_policy_default_selection_is_conservative_for_review_and_read_only() -> None:
    findings = (
        make_finding("safe-old", safety=SafetyLevel.SAFE),
        make_finding("caution-old", safety=SafetyLevel.CAUTION),
        make_finding("review-old", safety=SafetyLevel.REVIEW),
        make_finding(
            "registry-read-only",
            category_id="registry",
            kind=FindingKind.REGISTRY_KEY,
            safety=SafetyLevel.READ_ONLY,
            location=r"HKCU\Software\StaleApp",
        ),
        make_finding(
            "safe-recent",
            safety=SafetyLevel.SAFE,
            last_modified=NOW - timedelta(hours=1),
        ),
    )

    filtered = filter_scan_findings(findings, make_strategy(), now=NOW)
    selected_by_id = {finding.id: finding.selected_by_default for finding in filtered}

    assert selected_by_id == {
        "safe-old": True,
        "caution-old": True,
        "review-old": False,
        "registry-read-only": False,
        "safe-recent": False,
    }


def test_policy_filters_disabled_categories_and_excluded_paths() -> None:
    blocked_root = r"C:\Protected"
    strategy = make_strategy(
        enabled_categories=frozenset({"user_temp"}),
        default_selected_categories=frozenset({"user_temp"}),
        excluded_paths=frozenset({blocked_root}),
    )
    findings = (
        make_finding("disabled-category", category_id="windows_temp"),
        make_finding(
            "excluded-path",
            category_id="user_temp",
            location=blocked_root + r"\cache.tmp",
        ),
        make_finding(
            "allowed",
            category_id="user_temp",
            location=r"C:\Users\Ada\AppData\Local\Temp\cache.tmp",
        ),
    )

    filtered = filter_scan_findings(findings, strategy, now=NOW)

    assert [finding.id for finding in filtered] == ["allowed"]
    assert filtered[0].selected_by_default is True


def test_policy_hides_registry_findings_when_registry_scan_is_disabled() -> None:
    strategy = make_strategy(include_registry_scan=False)
    findings = (
        make_finding("safe-temp"),
        make_finding(
            "registry-read-only",
            category_id="registry",
            kind=FindingKind.REGISTRY_KEY,
            safety=SafetyLevel.READ_ONLY,
            location=r"HKCU\Software\StaleApp",
        ),
    )

    filtered = filter_scan_findings(findings, strategy, now=NOW)

    assert [finding.id for finding in filtered] == ["safe-temp"]
