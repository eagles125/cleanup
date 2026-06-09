# Contract: Cleanup Rule Plugin

## Purpose

A cleanup rule plugin discovers and classifies cleanup candidates. It never
deletes files, empties Recycle Bin contents, or mutates registry state.

## Required Metadata

- `plugin_id`: stable lowercase identifier.
- `display_name`: user-visible name.
- `version`: semantic version string.
- `categories`: one or more cleanup categories contributed by the plugin.
- `requires_elevation`: whether scanning may need administrator permission.

## Required Behavior

Plugins must implement discovery as a stream of findings:

```python
def scan(context: ScanContext) -> Iterable[CleanupFinding]:
    ...
```

`ScanContext` provides:

- current strategy snapshot
- cancellation token
- safe path helpers
- logging callback for non-fatal plugin diagnostics
- clock and environment accessors for testability

## Finding Requirements

Every yielded finding must include:

- category identifier
- kind
- display name
- location
- estimated size when practical
- safety class
- recommendation
- evidence string
- required permission marker

## Safety Rules

- Plugins must not delete, move, overwrite, or mutate discovered objects.
- Registry plugins must yield Read-only findings in the first release.
- Ambiguous paths, unresolved links, and protected locations must be Review or
  Read-only.
- Plugin failures must be reported as diagnostics and isolated from other
  plugins.

## Compatibility Rules

- Adding a plugin must not require changes to cleanup execution behavior.
- Plugin tests must prove discovery, classification, policy interaction, and
  dry-run safety.
