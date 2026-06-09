"""JSON persistence for cleanup strategy configuration."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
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

SUPPORTED_CATEGORIES = DEFAULT_ENABLED_CATEGORIES | DEFAULT_SELECTED_CATEGORIES
MAXIMUM_SELECTABLE_SAFETY = frozenset({SafetyLevel.SAFE, SafetyLevel.CAUTION})


class StrategyStoreError(ValueError):
    """Raised when a stored strategy is invalid."""


@dataclass(frozen=True, slots=True)
class StrategyLoadReport:
    """Strategy load result plus user-visible warnings."""

    strategy: CleanupStrategy
    warnings: tuple[str, ...] = ()
    ignored_categories: tuple[str, ...] = ()
    used_default: bool = False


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

    def load_with_report(self) -> StrategyLoadReport:
        """Load a strategy for the UI, falling back to defaults on invalid files."""

        if not self.path.exists():
            return StrategyLoadReport(default_strategy())
        try:
            with self.path.open(encoding="utf-8") as file:
                data = json.load(file)
            return strategy_from_json_with_report(data)
        except (OSError, json.JSONDecodeError, StrategyStoreError) as exc:
            return StrategyLoadReport(
                strategy=default_strategy(),
                warnings=(f"无法加载策略配置，已使用默认安全策略：{exc}",),
                used_default=True,
            )

    def save(self, strategy: CleanupStrategy) -> None:
        payload = strategy_to_json(strategy)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self.path.with_name(f"{self.path.name}.tmp")
        with temporary_path.open("w", encoding="utf-8") as file:
            json.dump(payload, file, ensure_ascii=False, indent=2, sort_keys=True)
            file.write("\n")
        temporary_path.replace(self.path)


def strategy_to_json(strategy: CleanupStrategy) -> dict[str, Any]:
    """Serialize a strategy to contract-compatible JSON."""

    _validate_selectable_safety(strategy.maximum_default_safety)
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

    return strategy_from_json_with_report(data).strategy


def strategy_from_json_with_report(data: object) -> StrategyLoadReport:
    """Parse strategy JSON and report ignored user-controlled values."""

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
    _validate_selectable_safety(safety)

    skip_recent_hours = _int_field(data, "skip_recent_hours", default=24)
    enabled_categories, ignored_enabled = _known_categories_with_ignored(
        data.get("enabled_categories", ()),
        known_categories=SUPPORTED_CATEGORIES,
    )
    default_selected_categories, ignored_default_selected = _known_categories_with_ignored(
        data.get("default_selected_categories", ()),
        known_categories=SUPPORTED_CATEGORIES,
    )
    ignored_categories = tuple(sorted(set(ignored_enabled) | set(ignored_default_selected)))
    warnings = (
        (f"已忽略未知清理类别：{', '.join(ignored_categories)}",) if ignored_categories else ()
    )

    try:
        strategy = CleanupStrategy(
            version=version,
            enabled_categories=enabled_categories,
            default_selected_categories=default_selected_categories,
            maximum_default_safety=safety,
            skip_recent_hours=skip_recent_hours,
            preview_only=_bool_field(data, "preview_only", default=False),
            include_third_party=_bool_field(data, "include_third_party", default=True),
            include_registry_scan=_bool_field(data, "include_registry_scan", default=True),
            excluded_paths=_normalized_paths(data.get("excluded_paths", ())),
        )
        return StrategyLoadReport(
            strategy=strategy,
            warnings=warnings,
            ignored_categories=ignored_categories,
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


def _known_categories_with_ignored(
    value: object,
    *,
    known_categories: frozenset[str],
) -> tuple[frozenset[str], tuple[str, ...]]:
    categories = _string_items(value)
    known = frozenset(category for category in categories if category in known_categories)
    ignored = tuple(
        sorted({category for category in categories if category not in known_categories})
    )
    return known, ignored


def _validate_selectable_safety(safety: SafetyLevel) -> None:
    if safety not in MAXIMUM_SELECTABLE_SAFETY:
        msg = "maximum_default_safety cannot default-select review or read-only findings"
        raise StrategyStoreError(msg)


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
