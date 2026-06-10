"""Default cleanup strategy values."""

from __future__ import annotations

from cleanup_assistant.core.models import CleanupStrategy, SafetyLevel

SUPPORTED_STRATEGY_VERSION = 1

DEFAULT_ENABLED_CATEGORIES = frozenset(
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
DEFAULT_SELECTED_CATEGORIES = frozenset(
    {
        "windows_temp",
        "user_temp",
        "browser_cache",
        "app_cache",
        "logs",
        "crash_dumps",
        "update_leftovers",
        "thumbnails",
        "recycle_bin",
    }
)
DEFAULT_SKIP_RECENT_HOURS = 24


def default_strategy() -> CleanupStrategy:
    """Return conservative default cleanup strategy."""

    return CleanupStrategy(
        version=SUPPORTED_STRATEGY_VERSION,
        enabled_categories=DEFAULT_ENABLED_CATEGORIES,
        default_selected_categories=DEFAULT_SELECTED_CATEGORIES,
        maximum_default_safety=SafetyLevel.CAUTION,
        skip_recent_hours=DEFAULT_SKIP_RECENT_HOURS,
        preview_only=False,
        include_third_party=True,
        include_registry_scan=True,
        excluded_paths=frozenset(),
    )
