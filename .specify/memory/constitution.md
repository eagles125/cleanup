<!--
Sync Impact Report
Version change: template -> 1.0.0
Modified principles:
- Template principle 1 -> I. Safety-First Cleaning
- Template principle 2 -> II. User-Controlled Strategy
- Template principle 3 -> III. Plugin Contracts and Extensibility
- Template principle 4 -> IV. Python and Windows Desktop Quality
- Template principle 5 -> V. Performance, Observability, and Version Control
Added sections:
- Windows Cleanup Scope and Safety Classes
- Development Workflow and Quality Gates
Removed sections:
- Placeholder SECTION_2_NAME and SECTION_3_NAME
Templates requiring updates:
- ✅ .specify/templates/plan-template.md
- ✅ .specify/templates/spec-template.md
- ✅ .specify/templates/tasks-template.md
- ✅ .specify/templates/commands/*.md (not present in this installation)
Follow-up items: None
-->

# Windows Cleanup Assistant Constitution

## Core Principles

### I. Safety-First Cleaning

The product MUST treat data deletion as a high-risk operation. Every cleanup run
MUST begin with scan-only discovery, classify each object, show risk and reason,
require explicit user confirmation, and record the outcome. Registry items are
read-only in the first release: the application MAY scan and classify suspected
obsolete registry entries, but MUST NOT delete or mutate registry keys. Any
future registry deletion capability MUST require backup export, restore
instructions, elevated confirmation, and a separate constitution amendment.

### II. User-Controlled Strategy

The product MUST expose clear, user-editable cleanup strategies. Users MUST be
able to enable or disable categories, control default selection behavior, set
risk thresholds, skip recent files, choose preview-only operation, and understand
why an item is recommended or excluded. Defaults MUST be conservative: high-risk
items are never selected automatically, protected system locations are excluded
unless a rule explicitly proves they are safe, and failed cleanup of one item
MUST NOT stop unrelated items from being handled.

### III. Plugin Contracts and Extensibility

Cleanup capability MUST be implemented through rule plugins with stable
contracts. A plugin MAY discover candidates, estimate size, classify risk,
explain evidence, and declare required permissions; it MUST NOT directly delete
files or mutate system state. All destructive work MUST flow through the core
plan-and-execute engine. New cleanup categories MUST be addable without changing
the UI event loop or core deletion semantics, and each plugin MUST have focused
tests that prove discovery, policy filtering, risk classification, and dry-run
behavior.

### IV. Python and Windows Desktop Quality

The application MUST use a dedicated Python environment and packaging workflow:
`uv` for dependency management, a project-local `.venv`, and PyInstaller for the
Windows distributable unless a documented plan revision replaces them. The
desktop UI MUST use PySide6/Qt Widgets, keep long-running work off the UI thread,
support cancellation and progress reporting, and use native Windows conventions
for paths, permissions, dialogs, icons, and accessibility. Code MUST be typed,
modular, formatted, linted, and tested with clear boundaries between core,
plugins, policy, UI, persistence, and packaging.

### V. Performance, Observability, and Version Control

Implementations MUST prefer efficient Python and Windows APIs on hot paths.
Scanning MUST stream results instead of loading whole directory trees into
memory, batch filesystem operations, throttle UI updates, cache safe metadata
when useful, avoid repeated expensive path and registry probes, and expose
cancel-safe checkpoints. Performance-sensitive changes MUST include a benchmark
or measurable test target. Every scan and cleanup run MUST produce structured
logs sufficient to diagnose skipped, failed, and completed actions. Git MUST be
used for version management: work happens on feature branches, documentation and
implementation changes are committed in coherent checkpoints, and generated
artifacts are either intentionally tracked or ignored.

## Windows Cleanup Scope and Safety Classes

The initial product scope covers Windows temporary files, user temporary files,
Recycle Bin contents, browser and application caches, system and application
logs, crash dumps, update leftovers, installer caches, thumbnail caches,
third-party application caches, and suspected obsolete registry entries.

All cleanup candidates MUST be assigned one of these safety classes:

- **Safe**: Routine temporary or cache data that can be deleted after user
  confirmation.
- **Caution**: Data that is usually disposable but may affect convenience,
  recent sessions, installer repair, or application startup time.
- **Review**: Data that requires user inspection and MUST NOT be selected by
  default.
- **Read-only**: Findings that are displayed for awareness but cannot be
  cleaned by the current release, including registry findings.

Rules MUST document why a class is assigned. A candidate with unknown ownership,
unresolved path, active lock, missing permission, or ambiguous purpose MUST be
classified as Review or Read-only.

## Development Workflow and Quality Gates

Specs MUST define user stories around independently testable workflows:
strategy configuration, scan and review, safe cleanup execution, audit log
review, and plugin extensibility. Plans MUST include the Python version,
dependency tooling, packaging path, UI threading model, plugin contract, policy
model, test approach, and performance targets.

Quality gates are mandatory before completion:

- Unit tests for plugin contracts, policy filtering, planning, logging, and
  safety classification.
- Integration tests for scan-plan-confirm-execute-log workflows using temporary
  test directories and mocked Windows-specific boundaries where needed.
- UI smoke tests or manual quickstart validation for the primary PySide6 flows.
- Static checks for formatting, linting, and typing.
- Performance checks for large directory scans and UI responsiveness.
- Git status reviewed before final reporting, with no accidental environment,
  build, cache, or private machine artifacts tracked.

## Governance

This constitution supersedes conflicting feature specs, plans, tasks, and ad hoc
implementation preferences. Amendments require a documented rationale, updated
dependent templates when affected, and a semantic version bump:

- MAJOR for changes that weaken safety, remove required gates, or redefine core
  architecture.
- MINOR for new principles, new safety classes, or materially expanded workflow
  requirements.
- PATCH for wording clarifications that do not change obligations.

Each feature review MUST verify compliance with the principles above. Any
intentional exception MUST be recorded in the implementation plan's Complexity
Tracking section with the safer alternative that was rejected and why.

**Version**: 1.0.0 | **Ratified**: 2026-06-09 | **Last Amended**: 2026-06-09
