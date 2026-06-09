"""JSON persistence for cleanup strategy configuration."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from cleanup_assistant.config.defaults import (
    DEFAULT_ENABLED_CATEGORIES,
    DEFAULT_SELECTED_CATEGORIES,
    SUPPORTED_STRATEGY_VERSION,
    default_strategy,
)
from cleanup_assistant.core.models import CleanupStrategy, SafetyLevel
from cleanup_assistant.core.paths import SafePathHelper


class StrategyStoreError(ValueError):
    """Raised when a stored strategy is invalid."""


class JsonStrategyStore:
    """Load and save cleanup strategy JSON."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> CleanupStrategy:
        if not self.path.exists():
            return default_strategy()
        with self.path.open(encoding="utf-8") as file:
            data = json.load(file)
        return strategy_from_json(data)

    def save(self, strategy: CleanupStrategy) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("w", encoding="utf-8") as file:
            json.dump(
                strategy_to_json(strategy),
                file,
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
            file.write("\n")


def strategy_to_json(strategy: CleanupStrategy) -> dict[str, Any]:
    """Serialize a strategy to contract-compatible JSON."""

    return {
        "version": strategy.version,
        "enabled_categories": sorted(strategy.enabled_categories),
        "default_selected_categories": sorted(strategy.default_selected_categories),
        "maximum_default_safety": strategy.maximum_default_safety.value,
        "skip_recent_hours": strategy.skip_recent_hours,
        "preview_only": strategy.preview_only,
        "include_third_party": strategy.include_third_party,
        "include_registry_scan": strategy.include_registry_scan,
        "excluded_paths": sorted(strategy.excluded_paths),
    }


def strategy_from_json(data: object) -> CleanupStrategy:
    """Parse and validate strategy JSON."""

    if not isinstance(data, Mapping):
        msg = "strategy JSON must be an object"
        raise StrategyStoreError(msg)

    version = _int_field(data, "version", default=SUPPORTED_STRATEGY_VERSION)
    if version != SUPPORTED_STRATEGY_VERSION:
        msg = f"unsupported strategy version: {version}"
        raise StrategyStoreError(msg)

    try:
        safety = SafetyLevel(data["maximum_default_safety"])
    except (KeyError, ValueError) as exc:
        msg = "invalid maximum_default_safety"
        raise StrategyStoreError(msg) from exc

    skip_recent_hours = _int_field(data, "skip_recent_hours", default=24)

    try:
        return CleanupStrategy(
            version=version,
            enabled_categories=_known_categories(
                data.get("enabled_categories", ()),
                known_categories=DEFAULT_ENABLED_CATEGORIES,
            ),
            default_selected_categories=_known_categories(
                data.get("default_selected_categories", ()),
                known_categories=DEFAULT_SELECTED_CATEGORIES,
            ),
            maximum_default_safety=safety,
            skip_recent_hours=skip_recent_hours,
            preview_only=_bool_field(data, "preview_only", default=False),
            include_third_party=_bool_field(data, "include_third_party", default=True),
            include_registry_scan=_bool_field(data, "include_registry_scan", default=True),
            excluded_paths=_normalized_paths(data.get("excluded_paths", ())),
        )
    except ValueError as exc:
        msg = str(exc)
        raise StrategyStoreError(msg) from exc


def _string_items(value: object) -> tuple[str, ...]:
    if not isinstance(value, list | tuple | set | frozenset):
        msg = "expected a sequence of strings"
        raise StrategyStoreError(msg)
    if not all(isinstance(item, str) for item in value):
        msg = "expected a sequence of strings"
        raise StrategyStoreError(msg)
    return tuple(value)


def _known_categories(value: object, *, known_categories: frozenset[str]) -> frozenset[str]:
    return frozenset(
        category for category in _string_items(value) if category in known_categories
    )


def _bool_field(data: Mapping[str, Any], key: str, *, default: bool) -> bool:
    value = data.get(key, default)
    if not isinstance(value, bool):
        msg = f"{key} must be a boolean"
        raise StrategyStoreError(msg)
    return value


def _int_field(data: Mapping[str, Any], key: str, *, default: int) -> int:
    value = data.get(key, default)
    if not isinstance(value, int) or isinstance(value, bool):
        msg = f"{key} must be an integer"
        raise StrategyStoreError(msg)
    return value


def _normalized_paths(value: object) -> frozenset[str]:
    safe_paths = SafePathHelper.default()
    return frozenset(safe_paths.normalize(path) for path in _string_items(value))
