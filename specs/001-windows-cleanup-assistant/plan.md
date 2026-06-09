# Implementation Plan: Windows Cleanup Assistant

**Branch**: `001-windows-cleanup-assistant` | **Date**: 2026-06-09 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/001-windows-cleanup-assistant/spec.md`

## Summary

Build a plugin-based Windows desktop cleanup assistant that lets users configure
cleanup strategy, scan broad cleanup categories, review categorized findings,
confirm approved file cleanup, execute item-level cleanup, and inspect durable
logs. The technical approach separates discovery plugins from the core policy
and execution engine, keeps registry findings read-only, and uses a responsive
PySide6 UI backed by cancellable background workers.

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: PySide6 for Qt Widgets UI; platformdirs for Windows
application data paths; stdlib dataclasses, pathlib, json, logging, sqlite3,
winreg, tempfile, shutil, concurrent.futures, queue, and ctypes for core
behavior; PyInstaller for packaging.

**Storage**: Local JSON strategy file plus JSON Lines run logs under the user's
application data directory. No server or external database is required for the
first release.

**Testing**: pytest, pytest-qt, pytest-benchmark, ruff, mypy. Integration tests
use temporary directories and mocked Windows-specific boundaries.

**Target Platform**: Windows 10 and Windows 11 desktop.

**Project Type**: Single Python desktop application.

**Performance Goals**: Stream scan findings as they are discovered; begin
showing results before full scan completion for 100,000 disposable test files;
cancel large scans within 2 seconds; keep UI interactions responsive during
scan and cleanup; avoid unbounded in-memory candidate accumulation.

**Constraints**: Registry findings are read-only; plugins cannot delete files
or mutate system state; destructive actions require a confirmed cleanup plan;
UI thread must not perform filesystem traversal or deletion; `.venv`, build
outputs, logs, caches, and local app state must not be tracked by Git.

**Scale/Scope**: First release covers core Windows cleanup categories,
Recycle Bin summary/action support, common browser/application caches,
third-party cache rules, logs, crash dumps, update leftovers, installer caches,
thumbnail caches, and read-only obsolete-registry findings.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- **Safety-first cleaning**: PASS. The architecture mandates scan-only
  discovery, safety classes, explicit confirmation, read-only registry
  findings, and item-level logs.
- **User-controlled strategy**: PASS. Strategy settings include category
  enablement, default selection, risk threshold, recent-file protection,
  preview-only mode, and third-party scanning control.
- **Plugin contracts**: PASS. Plugins only discover/classify candidates; the
  execution engine owns deletion and logging.
- **Python/Windows quality**: PASS. The plan uses Python 3.12, uv, `.venv`,
  PySide6/Qt Widgets, Windows app data paths, background workers, and
  PyInstaller.
- **Performance and observability**: PASS. Streaming scans, batching,
  cancellation, UI throttling, JSON Lines logs, and benchmarks are required.
- **Git workflow**: PASS. Work is on feature branch
  `001-windows-cleanup-assistant`; ignored artifacts are defined in
  `.gitignore`.

## Project Structure

### Documentation (this feature)

```text
specs/001-windows-cleanup-assistant/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── plugin-contract.md
│   ├── strategy-contract.md
│   └── ui-workflow-contract.md
└── tasks.md
```

### Source Code (repository root)

```text
pyproject.toml
uv.lock
src/
└── cleanup_assistant/
    ├── __init__.py
    ├── app.py
    ├── core/
    │   ├── models.py
    │   ├── safety.py
    │   ├── policy.py
    │   ├── planner.py
    │   ├── executor.py
    │   ├── logging_store.py
    │   └── paths.py
    ├── plugins/
    │   ├── __init__.py
    │   ├── contract.py
    │   ├── registry.py
    │   ├── builtins/
    │   │   ├── temp_files.py
    │   │   ├── recycle_bin.py
    │   │   ├── browser_cache.py
    │   │   ├── app_cache.py
    │   │   ├── logs.py
    │   │   ├── crash_dumps.py
    │   │   ├── update_leftovers.py
    │   │   ├── installer_cache.py
    │   │   └── thumbnails.py
    │   └── loader.py
    ├── config/
    │   ├── defaults.py
    │   └── store.py
    ├── ui/
    │   ├── main_window.py
    │   ├── models.py
    │   ├── workers.py
    │   ├── strategy_panel.py
    │   ├── results_panel.py
    │   └── log_panel.py
    └── resources/
        └── app.ico
tests/
├── unit/
│   ├── test_models.py
│   ├── test_policy.py
│   ├── test_planner.py
│   ├── test_executor.py
│   └── test_plugin_contract.py
├── integration/
│   ├── test_scan_plan_execute_log.py
│   └── test_builtin_plugins.py
├── ui/
│   └── test_main_window_smoke.py
└── performance/
    └── test_large_scan.py
scripts/
├── dev.ps1
├── test.ps1
└── package.ps1
```

**Structure Decision**: Use a single Python package with strict internal
boundaries. Core modules are UI-independent and testable without Qt. Plugins
depend on the contract and core models but not on the UI or executor. UI code
depends on core services through worker-facing interfaces. Scripts centralize
developer commands for uv, tests, and packaging.

## Phase 0: Research

Research decisions are captured in [research.md](./research.md). All technical
unknowns are resolved: UI toolkit, dependency management, packaging, plugin
contract, strategy storage, logging format, Windows API approach, threading,
and performance checks.

## Phase 1: Design and Contracts

Design artifacts are captured in:

- [data-model.md](./data-model.md)
- [contracts/plugin-contract.md](./contracts/plugin-contract.md)
- [contracts/strategy-contract.md](./contracts/strategy-contract.md)
- [contracts/ui-workflow-contract.md](./contracts/ui-workflow-contract.md)
- [quickstart.md](./quickstart.md)

Post-design constitution check remains PASS. The design keeps registry findings
read-only, prevents plugins from deleting files, uses cancellable workers, and
requires performance and safety verification tasks.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| None | The plan complies with the constitution. | Not applicable. |
