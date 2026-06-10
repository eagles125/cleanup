from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path

import pytest

from cleanup_assistant.config.defaults import default_strategy
from cleanup_assistant.core.models import CleanupFinding, FindingKind, SafetyLevel
from cleanup_assistant.plugins.contract import ScanContext, scan_validated_plugin
from cleanup_assistant.plugins.loader import load_plugins
from cleanup_assistant.ui.workers import CancellationToken

pytestmark = pytest.mark.integration

NOW = datetime(2026, 6, 9, 12, 0, tzinfo=UTC)

BUILTIN_PLUGIN_MODULES = (
    "cleanup_assistant.plugins.builtins.temp_files",
    "cleanup_assistant.plugins.builtins.recycle_bin",
    "cleanup_assistant.plugins.builtins.browser_cache",
    "cleanup_assistant.plugins.builtins.app_cache",
    "cleanup_assistant.plugins.builtins.logs",
    "cleanup_assistant.plugins.builtins.crash_dumps",
    "cleanup_assistant.plugins.builtins.update_leftovers",
    "cleanup_assistant.plugins.builtins.installer_cache",
    "cleanup_assistant.plugins.builtins.thumbnails",
    "cleanup_assistant.plugins.registry",
)

EXPECTED_BUILTIN_CATEGORIES = frozenset(
    {
        "windows_temp",
        "user_temp",
        "browser_cache",
        "app_cache",
        "logs",
        "crash_dumps",
        "update_leftovers",
        "installer_cache",
        "thumbnails",
        "recycle_bin",
        "registry",
    }
)


def make_context(environ: dict[str, str] | None = None) -> ScanContext:
    diagnostics: list[str] = []
    strategy = default_strategy()
    return ScanContext(
        strategy_snapshot={
            "enabled_categories": tuple(sorted(EXPECTED_BUILTIN_CATEGORIES)),
            "default_selected_categories": tuple(sorted(strategy.default_selected_categories)),
            "include_third_party": strategy.include_third_party,
            "include_registry_scan": strategy.include_registry_scan,
        },
        cancellation_token=CancellationToken(),
        safe_paths=None,
        log_diagnostic=diagnostics.append,
        clock=lambda: NOW,
        environ=environ
        or {
            "SystemRoot": r"C:\Windows",
            "TEMP": r"C:\Users\Ada\AppData\Local\Temp",
            "LOCALAPPDATA": r"C:\Users\Ada\AppData\Local",
        },
    )


def all_categories(findings: Iterable[CleanupFinding]) -> frozenset[str]:
    return frozenset(finding.category_id for finding in findings)


def write_fixture_file(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"discardable")


def make_builtin_scan_fixture(tmp_path: Path) -> tuple[dict[str, str], dict[str, str]]:
    root = tmp_path / "fixture-root"
    system_root = root / "Windows"
    user_temp = root / "Users" / "Ada" / "AppData" / "Local" / "Temp"
    local_app_data = root / "Users" / "Ada" / "AppData" / "Local"
    app_data = root / "Users" / "Ada" / "AppData" / "Roaming"
    program_data = root / "ProgramData"
    recycle_bin = root / "$Recycle.Bin" / "S-1-5-21-test"

    fixture_by_category = {
        "windows_temp": system_root / "Temp" / "windows.tmp",
        "user_temp": user_temp / "user.tmp",
        "browser_cache": local_app_data
        / "Google"
        / "Chrome"
        / "User Data"
        / "Default"
        / "Cache"
        / "chrome.bin",
        "app_cache": local_app_data / "ExampleVendor" / "ExampleApp" / "Cache" / "app.bin",
        "logs": program_data / "CleanupAssistantTest" / "Logs" / "service.log",
        "crash_dumps": local_app_data / "CrashDumps" / "app.exe.1234.dmp",
        "update_leftovers": system_root / "SoftwareDistribution" / "Download" / "update.tmp",
        "installer_cache": program_data / "Package Cache" / "installer.tmp",
        "thumbnails": local_app_data / "Microsoft" / "Windows" / "Explorer" / "thumbcache_001.db",
        "recycle_bin": recycle_bin / "$R12345.tmp",
    }
    fixture_files = tuple(fixture_by_category.values())
    for file_path in fixture_files:
        write_fixture_file(file_path)

    environ = {
        "SystemRoot": str(system_root),
        "TEMP": str(user_temp),
        "TMP": str(user_temp),
        "LOCALAPPDATA": str(local_app_data),
        "APPDATA": str(app_data),
        "ProgramData": str(program_data),
        "RECYCLE_BIN": str(recycle_bin),
    }
    expected_locations = {
        category_id: str(file_path) for category_id, file_path in fixture_by_category.items()
    }
    return environ, expected_locations


def make_firefox_profile_fixture(tmp_path: Path) -> tuple[dict[str, str], Path, Path]:
    local_app_data = tmp_path / "Users" / "Ada" / "AppData" / "Local"
    profile = local_app_data / "Mozilla" / "Firefox" / "Profiles" / "profile.default"
    cache_file = profile / "cache2" / "entries" / "cache-entry.bin"
    sensitive_file = profile / "places.sqlite"
    write_fixture_file(cache_file)
    write_fixture_file(sensitive_file)
    return {"LOCALAPPDATA": str(local_app_data)}, cache_file, sensitive_file


def test_builtin_plugin_modules_load_and_cover_required_categories() -> None:
    result = load_plugins(BUILTIN_PLUGIN_MODULES)

    assert result.failures == (), result.failures
    assert result.plugins, "内置插件列表应至少注册一个扫描插件。"

    category_ids = frozenset(
        category.id for plugin in result.plugins for category in plugin.categories
    )

    assert category_ids >= EXPECTED_BUILTIN_CATEGORIES


def test_builtin_plugins_discover_each_required_file_category(tmp_path: Path) -> None:
    result = load_plugins(BUILTIN_PLUGIN_MODULES)

    assert result.failures == (), result.failures
    environ, expected_locations = make_builtin_scan_fixture(tmp_path)

    findings = tuple(
        finding
        for plugin in result.plugins
        for finding in scan_validated_plugin(
            plugin,
            make_context(environ),
        )
    )
    discovered_categories = all_categories(findings)
    discovered_locations_by_category = {
        finding.category_id: finding.location
        for finding in findings
        if finding.category_id in expected_locations
    }

    assert discovered_categories >= (EXPECTED_BUILTIN_CATEGORIES - frozenset({"registry"}))
    assert discovered_locations_by_category == expected_locations
    assert all(Path(location).exists() for location in discovered_locations_by_category.values())
    assert all(finding.display_name for finding in findings)
    assert all(finding.location for finding in findings)
    assert all(finding.recommendation for finding in findings)
    assert all(finding.evidence for finding in findings)
    assert {finding.safety for finding in findings} >= {SafetyLevel.SAFE, SafetyLevel.CAUTION}


def test_builtin_browser_plugin_limits_firefox_scan_to_cache_directories(tmp_path: Path) -> None:
    result = load_plugins(("cleanup_assistant.plugins.builtins.browser_cache",))
    environ, cache_file, sensitive_file = make_firefox_profile_fixture(tmp_path)

    findings = tuple(
        finding
        for plugin in result.plugins
        for finding in scan_validated_plugin(plugin, make_context(environ))
    )
    locations = {finding.location for finding in findings}

    assert str(cache_file) in locations
    assert str(sensitive_file) not in locations


def test_builtin_registry_plugin_reports_any_real_findings_as_read_only() -> None:
    result = load_plugins(BUILTIN_PLUGIN_MODULES)
    registry_plugins = tuple(
        plugin
        for plugin in result.plugins
        if any(category.id == "registry" for category in plugin.categories)
    )

    assert registry_plugins, "内置 registry 插件必须注册并参与扫描。"

    findings = tuple(
        finding
        for plugin in registry_plugins
        for finding in scan_validated_plugin(
            plugin,
            make_context(
                {
                    "REGISTRY_STALE_KEYS": (
                        r"HKCU\Software\CleanupAssistantFixture;"
                        r"HKLM\Software\CleanupAssistantFixture"
                    )
                }
            ),
        )
    )

    assert len(findings) == 2
    assert all_categories(findings) == frozenset({"registry"})
    assert all(finding.kind is FindingKind.REGISTRY_KEY for finding in findings)
    assert all(finding.safety is SafetyLevel.READ_ONLY for finding in findings)
    assert all(finding.selected_by_default is False for finding in findings)
