# Windows Cleanup Assistant Design

## Goal

Build a Windows desktop cleanup assistant that scans temporary files, junk
files, third-party caches, update leftovers, installer caches, logs, crash
dumps, and suspected obsolete registry entries. The product prioritizes safety:
users review categorized findings, adjust strategy, confirm selected file
cleanup actions, and inspect a durable operation log.

## Confirmed Decisions

- Registry cleanup is conservative: the first release scans and displays
  suspected obsolete registry entries but does not delete or mutate registry
  keys.
- Cleanup coverage is broad, closer to CCleaner and Wise Disk Cleaner than a
  minimal temporary-file-only tool.
- The UI uses PySide6/Qt Widgets.
- The Python environment uses `uv`, a project-local `.venv`, and PyInstaller
  for Windows packaging.
- The architecture is plugin-based so new cleanup categories can be added
  without changing the deletion engine or UI event loop.
- Python code must prefer performant implementations on hot paths and prove
  performance-sensitive behavior with measurable checks.

## Architecture

The application is split into five major areas:

- **Core domain**: shared data models for cleanup candidates, safety classes,
  scan results, cleanup plans, execution results, and log events.
- **Plugin system**: cleanup rule plugins discover candidates and classify risk.
  Plugins cannot delete files or mutate the registry.
- **Policy engine**: user strategy controls which plugins run, which findings
  are selected by default, which risk classes are allowed, and which files are
  excluded by age, path, or permission constraints.
- **Execution engine**: converts selected candidates into a cleanup plan,
  requests final confirmation, deletes only approved file candidates, handles
  partial failure, and records all outcomes.
- **PySide6 UI**: presents a modern Windows tool layout with category
  navigation, scan results, strategy controls, progress/cancel actions, and
  operation logs.

## Data Flow

1. User edits or accepts the current cleanup strategy.
2. Scan coordinator runs enabled plugins in background workers.
3. Plugins stream cleanup candidates with category, size estimate, risk class,
   evidence, and required permissions.
4. Policy engine filters candidates and determines default selection state.
5. UI displays grouped results and allows user review.
6. Execution engine builds a cleanup plan from confirmed file candidates.
7. Cleanup runs in cancellable background work and writes structured logs.
8. UI presents freed space, skipped items, failures, and the log location.

Registry findings stop at step 5 in the first release because they are read-only.

## Error Handling

The system treats failures as item-level results wherever possible. Locked
files, missing permissions, disappeared paths, path traversal ambiguity,
junctions, symlinks, and active application caches are reported without stopping
unrelated cleanup work. Protected or ambiguous items fall back to Review or
Read-only safety classes. Any elevated-permission need is surfaced before
execution.

## Performance Design

Scanning must stream results and avoid holding entire directory trees in memory.
Large filesystem traversal uses iterators, batching, cancellable checkpoints,
and minimal metadata probes. UI updates are throttled so large scans do not
freeze the event loop. Repeated expensive discovery, such as known application
cache roots, can be cached when invalidation is clear. Performance-sensitive
changes require benchmarks or measurable tests for large directory scans and UI
responsiveness.

## Testing Strategy

The project uses test-first implementation for core behavior. Unit tests cover
models, plugin contracts, policy filtering, safety classification, plan
generation, logging, and execution decisions. Integration tests use temporary
directories and mocked Windows boundaries to validate scan, classify, confirm,
delete, and log flows. UI smoke validation verifies the primary PySide6
workflow. Static checks cover formatting, linting, and typing. Performance
checks guard large scan behavior and prevent obvious regressions.

## Git Workflow

Project governance lives on the main branch. Feature work uses a Spec Kit
feature branch. Commits should be small and coherent: constitution/template
updates, specification artifacts, planning artifacts, implementation increments,
and verification fixes are committed separately when practical.
