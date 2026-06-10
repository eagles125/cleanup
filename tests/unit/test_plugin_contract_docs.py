from __future__ import annotations

from pathlib import Path

from cleanup_assistant.plugins.contract import validate_plugin_contract
from cleanup_assistant.plugins.loader import load_plugins


def test_plugin_author_documentation_records_safety_and_extension_rules() -> None:
    docs = Path("docs/plugins.md").read_text(encoding="utf-8")

    assert "插件不得删除" in docs
    assert "scan(context" in docs
    assert "CleanupFinding" in docs
    assert "注册表" in docs and "只读" in docs
    assert "extension_paths" in docs
    assert "tests/fixtures/plugins/sample_cache_plugin.py" in docs


def test_documented_sample_plugin_validates_against_contract() -> None:
    result = load_plugins((), extension_paths=(Path("tests/fixtures/plugins").resolve(),))

    assert result.failures == ()
    assert len(result.plugins) == 1
    validate_plugin_contract(result.plugins[0])
