"""UI-facing adapters for cleanup strategy settings."""

from __future__ import annotations

from dataclasses import dataclass

from cleanup_assistant.config.defaults import (
    DEFAULT_ENABLED_CATEGORIES,
    DEFAULT_SELECTED_CATEGORIES,
    SUPPORTED_STRATEGY_VERSION,
)
from cleanup_assistant.core.models import CleanupStrategy, SafetyLevel

CATEGORY_LABELS: dict[str, str] = {
    "windows_temp": "Windows 临时文件",
    "user_temp": "用户临时文件",
    "browser_cache": "浏览器缓存",
    "app_cache": "应用缓存",
    "logs": "日志文件",
    "crash_dumps": "崩溃转储",
    "update_leftovers": "更新残留",
    "installer_cache": "安装器缓存",
    "thumbnails": "缩略图缓存",
    "recycle_bin": "回收站",
    "registry": "注册表扫描",
}


@dataclass(frozen=True, slots=True)
class StrategyCategoryState:
    """Editable state for one cleanup category row."""

    category_id: str
    label: str
    enabled: bool
    default_selected: bool


@dataclass(frozen=True, slots=True)
class StrategyState:
    """Qt-independent strategy state used by the strategy panel."""

    categories: tuple[StrategyCategoryState, ...]
    maximum_default_safety: SafetyLevel
    skip_recent_hours: int
    preview_only: bool
    include_third_party: bool
    include_registry_scan: bool
    excluded_paths: frozenset[str]
    version: int = SUPPORTED_STRATEGY_VERSION

    @classmethod
    def from_strategy(cls, strategy: CleanupStrategy) -> StrategyState:
        """Create UI state from the core strategy model."""

        known_categories = sorted(DEFAULT_ENABLED_CATEGORIES | DEFAULT_SELECTED_CATEGORIES)
        categories = tuple(
            StrategyCategoryState(
                category_id=category_id,
                label=CATEGORY_LABELS.get(category_id, category_id.replace("_", " ").title()),
                enabled=category_id in strategy.enabled_categories,
                default_selected=category_id in strategy.default_selected_categories,
            )
            for category_id in known_categories
        )
        return cls(
            version=strategy.version,
            categories=categories,
            maximum_default_safety=strategy.maximum_default_safety,
            skip_recent_hours=strategy.skip_recent_hours,
            preview_only=strategy.preview_only,
            include_third_party=strategy.include_third_party,
            include_registry_scan=strategy.include_registry_scan,
            excluded_paths=strategy.excluded_paths,
        )

    def to_strategy(self) -> CleanupStrategy:
        """Convert edited UI state back into the core strategy model."""

        return CleanupStrategy(
            version=self.version,
            enabled_categories=frozenset(
                category.category_id for category in self.categories if category.enabled
            ),
            default_selected_categories=frozenset(
                category.category_id for category in self.categories if category.default_selected
            ),
            maximum_default_safety=self.maximum_default_safety,
            skip_recent_hours=self.skip_recent_hours,
            preview_only=self.preview_only,
            include_third_party=self.include_third_party,
            include_registry_scan=self.include_registry_scan,
            excluded_paths=self.excluded_paths,
        )
