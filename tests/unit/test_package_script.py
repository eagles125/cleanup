from pathlib import Path


def test_package_script_collects_dynamic_cleanup_plugins() -> None:
    script = Path("scripts/package.ps1").read_text(encoding="utf-8")

    assert '"--collect-submodules", "cleanup_assistant.plugins"' in script
