import pytest

from cleanup_assistant.config.store import StrategyStoreError, strategy_from_json
from cleanup_assistant.core.models import SafetyLevel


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

    strategy = strategy_from_json(data)

    assert strategy.enabled_categories == frozenset({"windows_temp"})
    assert strategy.default_selected_categories == frozenset({"logs"})
    assert strategy.maximum_default_safety is SafetyLevel.CAUTION
