from collections.abc import Iterable
from datetime import UTC, datetime

import pytest

from cleanup_assistant.core.models import (
    CleanupCategory,
    CleanupFinding,
    FindingKind,
    SafetyLevel,
)
from cleanup_assistant.plugins.contract import (
    CleanupPlugin,
    PluginContractError,
    ScanContext,
    scan_validated_plugin,
    validate_finding_from_plugin,
    validate_plugin_contract,
)

NOW = datetime(2026, 6, 9, 12, 0, tzinfo=UTC)


class NeverCancelled:
    def is_cancelled(self) -> bool:
        return False


def make_context() -> ScanContext:
    diagnostics: list[str] = []
    return ScanContext(
        strategy_snapshot={"enabled_categories": ("user_temp", "registry")},
        cancellation_token=NeverCancelled(),
        safe_paths=None,
        log_diagnostic=diagnostics.append,
        clock=lambda: NOW,
        environ={"TEMP": r"C:\Users\Ada\AppData\Local\Temp"},
    )


def make_finding(
    *,
    kind: FindingKind = FindingKind.FILE,
    safety: SafetyLevel = SafetyLevel.SAFE,
    category_id: str = "user_temp",
) -> CleanupFinding:
    return CleanupFinding(
        id=f"{category_id}-1",
        category_id=category_id,
        kind=kind,
        display_name="Disposable cache entry",
        location=r"C:\Users\Ada\AppData\Local\Temp\cache.tmp",
        estimated_size_bytes=512,
        safety=safety,
        recommendation="Review and delete through the core executor only.",
        evidence=("Produced by a read-only scan.",),
        selected_by_default=False,
        requires_elevation=False,
        last_modified=NOW,
    )


class StaticFindingPlugin:
    plugin_id = "user_temp_plugin"
    display_name = "User temp files"
    version = "1.0.0"
    categories: tuple[CleanupCategory, ...] = (
        CleanupCategory(
            id="user_temp",
            label="User temporary files",
            description="Files from the current user's temp directory.",
            source="built_in",
            requires_elevation=False,
            default_enabled=True,
        ),
    )
    requires_elevation = False

    def scan(self, context: ScanContext) -> Iterable[CleanupFinding]:
        yield make_finding()


class RegistryFindingPlugin(StaticFindingPlugin):
    plugin_id = "registry_readonly"
    display_name = "Registry read-only scan"
    categories: tuple[CleanupCategory, ...] = (
        CleanupCategory(
            id="registry",
            label="Registry findings",
            description="Suspected stale registry keys shown for review only.",
            source="built_in",
            requires_elevation=False,
            default_enabled=True,
        ),
    )

    def scan(self, context: ScanContext) -> Iterable[CleanupFinding]:
        yield make_finding(
            kind=FindingKind.REGISTRY_KEY,
            safety=SafetyLevel.READ_ONLY,
            category_id="registry",
        )


def test_valid_plugin_contract_exposes_metadata_and_scan_only() -> None:
    plugin = StaticFindingPlugin()

    validate_plugin_contract(plugin)

    assert isinstance(plugin, CleanupPlugin)
    assert not hasattr(plugin, "delete")
    findings = list(plugin.scan(make_context()))
    assert len(findings) == 1
    assert all(isinstance(finding, CleanupFinding) for finding in findings)
    assert findings[0].safety is SafetyLevel.SAFE
    assert findings[0].evidence


@pytest.mark.parametrize("method_name", ["delete", "cleanup", "purge"])
def test_plugin_contract_rejects_destructive_capabilities(method_name: str) -> None:
    plugin = StaticFindingPlugin()
    setattr(plugin, method_name, lambda finding: None)

    with pytest.raises(PluginContractError, match=method_name):
        validate_plugin_contract(plugin)


def test_registry_plugin_scan_can_only_return_read_only_findings() -> None:
    plugin = RegistryFindingPlugin()

    validate_plugin_contract(plugin)

    findings = list(plugin.scan(make_context()))
    assert findings
    assert all(finding.kind is FindingKind.REGISTRY_KEY for finding in findings)
    assert all(finding.safety is SafetyLevel.READ_ONLY for finding in findings)
    assert all(finding.selected_by_default is False for finding in findings)


def test_plugin_finding_validation_rejects_registry_category_as_file_safe() -> None:
    bad_finding = make_finding(
        kind=FindingKind.FILE,
        safety=SafetyLevel.SAFE,
        category_id="registry",
    )

    with pytest.raises(PluginContractError, match="registry"):
        validate_finding_from_plugin(RegistryFindingPlugin(), bad_finding)


def test_plugin_finding_validation_rejects_registry_kind_without_read_only_safety() -> None:
    bad_finding = make_finding(
        kind=FindingKind.REGISTRY_KEY,
        safety=SafetyLevel.SAFE,
        category_id="registry",
    )

    with pytest.raises(PluginContractError, match="READ_ONLY"):
        validate_finding_from_plugin(RegistryFindingPlugin(), bad_finding)


def test_plugin_finding_validation_accepts_registry_read_only_output() -> None:
    finding = make_finding(
        kind=FindingKind.REGISTRY_KEY,
        safety=SafetyLevel.READ_ONLY,
        category_id="registry",
    )

    validate_finding_from_plugin(RegistryFindingPlugin(), finding)


def test_scan_validated_plugin_rejects_bad_plugin_output() -> None:
    class BadRegistryPlugin(RegistryFindingPlugin):
        def scan(self, context: ScanContext) -> Iterable[CleanupFinding]:
            yield make_finding(
                kind=FindingKind.FILE,
                safety=SafetyLevel.SAFE,
                category_id="registry",
            )

    with pytest.raises(PluginContractError, match="registry"):
        tuple(scan_validated_plugin(BadRegistryPlugin(), make_context()))
