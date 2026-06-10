from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from cleanup_assistant.core.models import CleanupFinding, SafetyLevel
from cleanup_assistant.plugins.contract import ScanContext, scan_validated_plugin
from cleanup_assistant.plugins.loader import load_plugins
from cleanup_assistant.ui.workers import CancellationToken

pytestmark = pytest.mark.integration

NOW = datetime(2026, 6, 10, 13, 0, tzinfo=UTC)


def make_context(cache_dir: Path) -> ScanContext:
    diagnostics: list[str] = []
    return ScanContext(
        strategy_snapshot={
            "enabled_categories": ("sample_cache",),
            "include_third_party": True,
        },
        cancellation_token=CancellationToken(),
        safe_paths=None,
        log_diagnostic=diagnostics.append,
        clock=lambda: NOW,
        environ={"SAMPLE_CACHE_DIR": str(cache_dir)},
    )


def test_extension_plugin_path_loads_sample_cache_plugin_and_scans_fixture(
    tmp_path: Path,
) -> None:
    cache_dir = tmp_path / "sample-cache"
    cache_dir.mkdir()
    cache_file = cache_dir / "discardable.cache"
    cache_file.write_bytes(b"x" * 128)
    extension_dir = Path("tests/fixtures/plugins").resolve()

    result = load_plugins((), extension_paths=(extension_dir,))

    assert result.failures == ()
    assert [plugin.plugin_id for plugin in result.plugins] == ["sample_cache_plugin"]

    findings = tuple(
        finding
        for plugin in result.plugins
        for finding in scan_validated_plugin(plugin, make_context(cache_dir))
    )

    assert len(findings) == 1
    assert isinstance(findings[0], CleanupFinding)
    assert findings[0].category_id == "sample_cache"
    assert findings[0].location == str(cache_file)
    assert findings[0].safety is SafetyLevel.SAFE


def test_extension_plugin_path_isolated_from_python_import_path(tmp_path: Path) -> None:
    extension_dir = Path("tests/fixtures/plugins").resolve()

    first = load_plugins((), extension_paths=(extension_dir,))
    second = load_plugins(("sample_cache_plugin",))

    assert [plugin.plugin_id for plugin in first.plugins] == ["sample_cache_plugin"]
    assert second.plugins == ()
    assert second.failures
