import json
from pathlib import Path

import pytest

from cleanup_assistant.config.store import (
    JsonStrategyStore,
    StrategyStoreError,
    strategy_from_json,
    strategy_from_json_with_report,
    strategy_to_json,
)
from cleanup_assistant.core.models import CleanupStrategy, SafetyLevel


def base_strategy_json() -> dict[str, object]:
    return {
        "version": 1,
        "enabled_categories": ["windows_temp"],
        "default_selected_categories": ["windows_temp"],
        "maximum_default_safety": "caution",
        "skip_recent_hours": 24,
        "preview_only": False,
        "include_third_party": True,
        "include_registry_scan": True,
        "excluded_paths": [],
    }


def test_strategy_rejects_string_bool_values() -> None:
    data = base_strategy_json()
    data["preview_only"] = "false"

    with pytest.raises(StrategyStoreError, match="preview_only"):
        strategy_from_json(data)


def test_strategy_rejects_boolean_version_values() -> None:
    data = base_strategy_json()
    data["version"] = True

    with pytest.raises(StrategyStoreError, match="version"):
        strategy_from_json(data)


def test_strategy_rejects_non_object_json() -> None:
    with pytest.raises(StrategyStoreError, match="object"):
        strategy_from_json(["not", "an", "object"])


def test_strategy_wraps_skip_recent_hours_type_errors() -> None:
    data = base_strategy_json()
    data["skip_recent_hours"] = "soon"

    with pytest.raises(StrategyStoreError, match="skip_recent_hours"):
        strategy_from_json(data)


def test_strategy_normalizes_excluded_paths_on_load() -> None:
    data = base_strategy_json()
    data["excluded_paths"] = [r"C:/Protected/", r"C:\Users\Ada\AppData\Local\Temp\\"]

    strategy = strategy_from_json(data)

    assert strategy.excluded_paths == frozenset(
        {
            r"c:\protected",
            r"c:\users\ada\appdata\local\temp",
        }
    )


def test_strategy_ignores_unknown_categories_while_preserving_known_categories() -> None:
    data = base_strategy_json()
    data["enabled_categories"] = ["windows_temp", "not_a_real_category"]
    data["default_selected_categories"] = ["logs", "not_a_real_category"]

    report = strategy_from_json_with_report(data)
    strategy = report.strategy

    assert strategy.enabled_categories == frozenset({"windows_temp"})
    assert strategy.default_selected_categories == frozenset({"logs"})
    assert strategy.maximum_default_safety is SafetyLevel.CAUTION
    assert report.ignored_categories == ("not_a_real_category",)
    assert "not_a_real_category" in report.warnings[0]


def test_installer_cache_is_a_supported_configurable_category() -> None:
    data = base_strategy_json()
    data["enabled_categories"] = ["installer_cache"]

    strategy = strategy_from_json(data)

    assert "installer_cache" in strategy.enabled_categories


@pytest.mark.parametrize("safety", ["review", "read_only"])
def test_strategy_rejects_unsafe_default_safety_values(safety: str) -> None:
    data = base_strategy_json()
    data["maximum_default_safety"] = safety

    with pytest.raises(StrategyStoreError, match="default-select"):
        strategy_from_json(data)


def test_strategy_serialization_rejects_unloadable_safety_values() -> None:
    strategy = CleanupStrategy(
        version=1,
        enabled_categories=frozenset({"windows_temp"}),
        default_selected_categories=frozenset({"windows_temp"}),
        maximum_default_safety=SafetyLevel.CAUTION,
        skip_recent_hours=24,
        preview_only=False,
        include_third_party=True,
        include_registry_scan=True,
    )
    strategy.maximum_default_safety = SafetyLevel.REVIEW

    with pytest.raises(StrategyStoreError, match="default-select"):
        strategy_to_json(strategy)


def test_json_strategy_store_keeps_existing_file_when_save_validation_fails(
    tmp_path: Path,
) -> None:
    strategy_path = tmp_path / "strategy.json"
    store = JsonStrategyStore(strategy_path)
    valid_strategy = CleanupStrategy(
        version=1,
        enabled_categories=frozenset({"windows_temp"}),
        default_selected_categories=frozenset({"windows_temp"}),
        maximum_default_safety=SafetyLevel.CAUTION,
        skip_recent_hours=24,
        preview_only=False,
        include_third_party=True,
        include_registry_scan=True,
    )
    invalid_strategy = CleanupStrategy(
        version=1,
        enabled_categories=frozenset({"logs"}),
        default_selected_categories=frozenset({"logs"}),
        maximum_default_safety=SafetyLevel.CAUTION,
        skip_recent_hours=24,
        preview_only=True,
        include_third_party=False,
        include_registry_scan=False,
    )
    invalid_strategy.maximum_default_safety = SafetyLevel.READ_ONLY

    store.save(valid_strategy)
    original_content = strategy_path.read_text(encoding="utf-8")

    with pytest.raises(StrategyStoreError, match="default-select"):
        store.save(invalid_strategy)

    assert strategy_path.read_text(encoding="utf-8") == original_content
    assert store.load().maximum_default_safety is SafetyLevel.CAUTION


def test_json_strategy_store_persists_user_modified_strategy(tmp_path: Path) -> None:
    strategy_path = tmp_path / "strategy.json"
    store = JsonStrategyStore(strategy_path)
    strategy = CleanupStrategy(
        version=1,
        enabled_categories=frozenset({"browser_cache", "logs", "registry"}),
        default_selected_categories=frozenset({"logs"}),
        maximum_default_safety=SafetyLevel.SAFE,
        skip_recent_hours=72,
        preview_only=True,
        include_third_party=False,
        include_registry_scan=True,
        excluded_paths=frozenset(
            {
                r"C:\Users\Ada\AppData\Local\Temp\Pinned",
                r"D:\Keep",
            }
        ),
    )

    store.save(strategy)

    saved_json = json.loads(strategy_path.read_text(encoding="utf-8"))
    assert saved_json == {
        "version": 1,
        "enabled_categories": ["browser_cache", "logs", "registry"],
        "default_selected_categories": ["logs"],
        "maximum_default_safety": "safe",
        "skip_recent_hours": 72,
        "preview_only": True,
        "include_third_party": False,
        "include_registry_scan": True,
        "excluded_paths": [
            r"C:\Users\Ada\AppData\Local\Temp\Pinned",
            r"D:\Keep",
        ],
    }

    loaded_strategy = store.load()

    assert loaded_strategy.enabled_categories == frozenset({"browser_cache", "logs", "registry"})
    assert loaded_strategy.default_selected_categories == frozenset({"logs"})
    assert loaded_strategy.maximum_default_safety is SafetyLevel.SAFE
    assert loaded_strategy.skip_recent_hours == 72
    assert loaded_strategy.preview_only is True
    assert loaded_strategy.include_third_party is False
    assert loaded_strategy.include_registry_scan is True
    assert loaded_strategy.excluded_paths == frozenset(
        {
            r"c:\users\ada\appdata\local\temp\pinned",
            r"d:\keep",
        }
    )
