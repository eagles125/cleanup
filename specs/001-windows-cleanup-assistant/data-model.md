# Data Model: Windows Cleanup Assistant

## CleanupStrategy

Represents user-controlled scan and cleanup policy.

**Fields**

- `enabled_categories`: set of category identifiers allowed to scan.
- `default_selected_categories`: set of category identifiers selected by default.
- `maximum_default_safety`: highest safety class allowed for automatic selection.
- `skip_recent_hours`: minimum age for candidates selected by default.
- `preview_only`: prevents destructive cleanup execution when true.
- `include_third_party`: allows third-party application cache plugins.
- `include_registry_scan`: allows read-only registry plugins.
- `excluded_paths`: user or system paths that scans must ignore.

**Validation Rules**

- `Review` and `Read-only` findings are never selected by default.
- `preview_only` prevents cleanup plan execution.
- Registry findings remain read-only even when registry scanning is enabled.

## CleanupCategory

Represents a cleanup area exposed to users.

**Fields**

- `id`: stable machine-readable category identifier.
- `label`: user-visible category name.
- `description`: user-visible explanation.
- `source`: built-in or extension-provided.
- `requires_elevation`: whether scanning or cleanup may need administrator rights.
- `default_enabled`: whether the category participates in default scans.

## CleanupFinding

Represents one scan result.

**Fields**

- `id`: stable identifier for the scan run.
- `category_id`: category that produced the finding.
- `kind`: file, directory, recycle-bin item, registry key, or logical group.
- `display_name`: user-visible name.
- `location`: path, registry key, or logical location.
- `estimated_size_bytes`: optional estimated size.
- `safety`: Safe, Caution, Review, or Read-only.
- `recommendation`: user-readable recommended action.
- `evidence`: why the item was found and classified.
- `selected_by_default`: policy-derived selection state.
- `requires_elevation`: whether cleanup needs administrator rights.
- `last_modified`: optional timestamp used by age-based policy.

**State Transitions**

Scanned -> Filtered -> User Selected -> Planned -> Completed, Skipped, or
Failed. Read-only findings stop at Scanned or Filtered and cannot become
Planned.

## CleanupPlan

Represents a confirmed destructive action list.

**Fields**

- `id`: unique plan identifier.
- `created_at`: timestamp.
- `strategy_summary`: strategy snapshot used for the scan.
- `items`: approved file or directory findings eligible for deletion.
- `estimated_total_bytes`: sum of available size estimates.
- `requires_elevation`: whether any item needs administrator rights.

**Validation Rules**

- No Read-only finding is allowed in `items`.
- No registry finding is allowed in `items` for the first release.
- A plan cannot be created when `preview_only` is true.

## ExecutionResult

Represents cleanup outcome for one item.

**Fields**

- `finding_id`: finding that was attempted.
- `status`: completed, skipped, failed, or cancelled.
- `bytes_freed`: optional actual freed bytes.
- `message`: user-readable outcome.
- `error_code`: optional diagnostic code.

## RunLog

Represents a scan or cleanup run history entry.

**Fields**

- `run_id`: unique run identifier.
- `run_type`: scan or cleanup.
- `started_at` and `finished_at`: timestamps.
- `strategy_summary`: settings used.
- `totals`: counts and byte totals by status and safety class.
- `events`: append-only structured events.

## RuleExtension

Represents a cleanup rule provider.

**Fields**

- `plugin_id`: stable identifier.
- `version`: extension version.
- `categories`: categories contributed.
- `capabilities`: discovery capabilities and required permissions.

**Validation Rules**

- Extensions cannot expose deletion callbacks.
- Extensions must produce findings with safety class and evidence.
