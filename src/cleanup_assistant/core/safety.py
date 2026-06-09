"""Safety level helpers used by policy and planner code."""

from __future__ import annotations

from cleanup_assistant.core.models import SafetyLevel

_SAFETY_RANKS: dict[SafetyLevel, int] = {
    SafetyLevel.SAFE: 0,
    SafetyLevel.CAUTION: 1,
    SafetyLevel.REVIEW: 2,
    SafetyLevel.READ_ONLY: 3,
}

_DEFAULT_SELECTABLE: frozenset[SafetyLevel] = frozenset(
    {SafetyLevel.SAFE, SafetyLevel.CAUTION}
)


def safety_rank(level: SafetyLevel) -> int:
    """Return a stable rank where lower means safer."""

    return _SAFETY_RANKS[level]


def safety_sort_key(level: SafetyLevel) -> tuple[int, str]:
    """Sort key for deterministic safety ordering."""

    return (safety_rank(level), level.value)


def is_at_or_below(level: SafetyLevel, maximum: SafetyLevel) -> bool:
    """Return true when ``level`` is no riskier than ``maximum``."""

    return safety_rank(level) <= safety_rank(maximum)


def can_default_select(level: SafetyLevel, maximum: SafetyLevel) -> bool:
    """Conservative default selection guard."""

    return level in _DEFAULT_SELECTABLE and is_at_or_below(level, maximum)


def ordered_safety_levels() -> tuple[SafetyLevel, ...]:
    """Return safety levels in documented order."""

    return tuple(sorted(SafetyLevel, key=safety_sort_key))
