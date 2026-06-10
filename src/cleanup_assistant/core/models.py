"""Domain models shared by scanning, planning, execution, and logging."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class SafetyLevel(Enum):
    """Safety level assigned to every cleanup finding."""

    SAFE = "safe"
    CAUTION = "caution"
    REVIEW = "review"
    READ_ONLY = "read_only"


class FindingKind(Enum):
    """Kind of object represented by a cleanup finding."""

    FILE = "file"
    DIRECTORY = "directory"
    RECYCLE_BIN_ITEM = "recycle_bin_item"
    REGISTRY_KEY = "registry_key"
    LOGICAL_GROUP = "logical_group"


class ExecutionStatus(Enum):
    """Single item execution outcome."""

    COMPLETED = "completed"
    SKIPPED = "skipped"
    FAILED = "failed"
    CANCELLED = "cancelled"


class RunType(Enum):
    """Persisted run type."""

    SCAN = "scan"
    CLEANUP = "cleanup"


@dataclass(slots=True)
class CleanupStrategy:
    """User-controlled policy snapshot."""

    version: int
    enabled_categories: frozenset[str]
    default_selected_categories: frozenset[str]
    maximum_default_safety: SafetyLevel
    skip_recent_hours: int
    preview_only: bool
    include_third_party: bool
    include_registry_scan: bool
    excluded_paths: frozenset[str] = field(default_factory=frozenset)

    def __post_init__(self) -> None:
        self.enabled_categories = frozenset(self.enabled_categories)
        self.default_selected_categories = frozenset(self.default_selected_categories)
        self.excluded_paths = frozenset(self.excluded_paths)
        if self.skip_recent_hours < 0:
            msg = "skip_recent_hours must be >= 0"
            raise ValueError(msg)


@dataclass(slots=True)
class CleanupCategory:
    """Cleanup category contributed by a built-in or extension plugin."""

    id: str
    label: str
    description: str
    source: str
    requires_elevation: bool
    default_enabled: bool


@dataclass(slots=True)
class CleanupFinding:
    """Single scan result shown for review and optional planning."""

    id: str
    category_id: str
    kind: FindingKind
    display_name: str
    location: str
    estimated_size_bytes: int | None
    safety: SafetyLevel
    recommendation: str
    evidence: tuple[str, ...]
    selected_by_default: bool
    requires_elevation: bool
    last_modified: datetime | None = None

    def __post_init__(self) -> None:
        self.evidence = tuple(self.evidence)
        if self.estimated_size_bytes is not None and self.estimated_size_bytes < 0:
            msg = "estimated_size_bytes must be >= 0"
            raise ValueError(msg)


@dataclass(slots=True)
class CleanupPlan:
    """Confirmed destructive cleanup plan."""

    id: str
    created_at: datetime
    strategy_summary: Mapping[str, Any]
    items: tuple[CleanupFinding, ...]
    estimated_total_bytes: int
    requires_elevation: bool

    def __post_init__(self) -> None:
        self.items = tuple(self.items)
        if self.estimated_total_bytes < 0:
            msg = "estimated_total_bytes must be >= 0"
            raise ValueError(msg)
        for item in self.items:
            if item.kind not in (
                FindingKind.FILE,
                FindingKind.DIRECTORY,
                FindingKind.RECYCLE_BIN_ITEM,
            ):
                msg = f"CleanupPlan cannot contain unsupported item kind: {item.kind.value}"
                raise ValueError(msg)
            if item.safety is SafetyLevel.READ_ONLY:
                msg = f"CleanupPlan cannot contain read-only item: {item.id}"
                raise ValueError(msg)


@dataclass(slots=True)
class ExecutionResult:
    """Result for one cleanup plan item."""

    finding_id: str
    status: ExecutionStatus
    bytes_freed: int | None
    message: str
    error_code: str | None = None

    def __post_init__(self) -> None:
        if self.bytes_freed is not None and self.bytes_freed < 0:
            msg = "bytes_freed must be >= 0"
            raise ValueError(msg)


@dataclass(slots=True)
class RunLog:
    """Structured scan or cleanup history entry."""

    run_id: str
    run_type: RunType
    started_at: datetime
    finished_at: datetime | None
    strategy_summary: Mapping[str, Any]
    totals: Mapping[str, Any]
    events: tuple[Mapping[str, Any], ...]

    def __post_init__(self) -> None:
        self.events = tuple(self.events)
