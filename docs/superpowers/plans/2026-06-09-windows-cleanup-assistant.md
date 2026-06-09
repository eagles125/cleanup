# Windows Cleanup Assistant Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a safe, plugin-based Windows desktop cleanup assistant with strategy configuration, scan/review, confirmed cleanup, logs, extension support, and performance-focused Python implementation.

**Architecture:** Use a single Python package with strict boundaries between core domain models, plugin discovery, policy, cleanup planning/execution, logging, configuration, and PySide6 UI. Plugins only discover and classify findings; the core executor owns destructive operations after user confirmation.

**Tech Stack:** Python 3.12, uv, `.venv`, PySide6/Qt Widgets, PyInstaller, pytest, pytest-qt, pytest-benchmark, ruff, mypy.

---

## Source of Truth

Implement from these documents in order:

- `specs/001-windows-cleanup-assistant/spec.md`
- `specs/001-windows-cleanup-assistant/plan.md`
- `specs/001-windows-cleanup-assistant/tasks.md`
- `specs/001-windows-cleanup-assistant/contracts/plugin-contract.md`
- `specs/001-windows-cleanup-assistant/contracts/strategy-contract.md`
- `specs/001-windows-cleanup-assistant/contracts/ui-workflow-contract.md`
- `.specify/memory/constitution.md`

## File Structure

Create and modify the files listed in `specs/001-windows-cleanup-assistant/plan.md`.
Keep these boundaries:

- `src/cleanup_assistant/core/`: UI-independent domain, policy, planning,
  execution, logging, and path helpers.
- `src/cleanup_assistant/plugins/`: plugin contracts, loader, built-in cleanup
  rules, and read-only registry findings.
- `src/cleanup_assistant/config/`: defaults and local strategy persistence.
- `src/cleanup_assistant/ui/`: PySide6 windows, panels, table models, and
  cancellable workers.
- `tests/`: unit, integration, UI smoke, and performance gates.

## Execution Checkpoints

### Task 1: Setup and Foundation

**Files:** `pyproject.toml`, `scripts/*.ps1`, `src/cleanup_assistant/**`, `tests/**`

- [ ] Run Spec Kit tasks T001-T025 from `specs/001-windows-cleanup-assistant/tasks.md`.
- [ ] Write tests before implementation for T008-T012.
- [ ] Verify foundational behavior:

```powershell
uv run pytest tests/unit -v
uv run ruff check .
```

- [ ] Commit:

```powershell
git add pyproject.toml scripts src tests
git commit -m "feat: add cleanup assistant foundation"
```

### Task 2: Strategy Configuration

**Files:** `src/cleanup_assistant/config/store.py`, `src/cleanup_assistant/ui/strategy_panel.py`, `src/cleanup_assistant/ui/models.py`, `src/cleanup_assistant/ui/main_window.py`, `src/cleanup_assistant/app.py`

- [ ] Run Spec Kit tasks T026-T034.
- [ ] Confirm tests fail before implementation.
- [ ] Verify:

```powershell
uv run pytest tests/unit/test_strategy_store.py tests/ui/test_strategy_panel.py -v
```

- [ ] Commit:

```powershell
git add src tests
git commit -m "feat: add cleanup strategy configuration"
```

### Task 3: Scan and Review

**Files:** `src/cleanup_assistant/plugins/**`, `src/cleanup_assistant/ui/workers.py`, `src/cleanup_assistant/ui/results_panel.py`, `src/cleanup_assistant/ui/main_window.py`

- [ ] Run Spec Kit tasks T035-T053.
- [ ] Implement plugin discovery as streaming iterables with cancellation checks.
- [ ] Keep registry findings Read-only.
- [ ] Verify:

```powershell
uv run pytest tests/integration/test_builtin_plugins.py tests/integration/test_scan_workflow.py tests/performance/test_large_scan.py tests/ui/test_results_panel.py -v
```

- [ ] Commit:

```powershell
git add src tests
git commit -m "feat: add streaming scan and review workflow"
```

### Task 4: Confirmed Cleanup Execution

**Files:** `src/cleanup_assistant/core/executor.py`, `src/cleanup_assistant/ui/workers.py`, `src/cleanup_assistant/ui/main_window.py`

- [ ] Run Spec Kit tasks T054-T061.
- [ ] Ensure cleanup plans reject registry and Read-only findings.
- [ ] Verify:

```powershell
uv run pytest tests/integration/test_scan_plan_execute_log.py tests/ui/test_cleanup_confirmation.py -v
```

- [ ] Commit:

```powershell
git add src tests
git commit -m "feat: add confirmed file cleanup execution"
```

### Task 5: Logs, Extension Support, and Polish

**Files:** `src/cleanup_assistant/core/logging_store.py`, `src/cleanup_assistant/ui/log_panel.py`, `src/cleanup_assistant/plugins/loader.py`, `docs/*.md`, `README.md`

- [ ] Run Spec Kit tasks T062-T085.
- [ ] Verify:

```powershell
uv run ruff format --check .
uv run ruff check .
uv run mypy src
uv run pytest -v
uv run pytest tests/performance -v
.\\scripts\\package.ps1
git status --short --branch
```

- [ ] Commit:

```powershell
git add README.md docs src tests scripts
git commit -m "feat: add logs extensions packaging and verification"
```

## Self-Review

- [ ] Every FR in `spec.md` maps to at least one task in `tasks.md`.
- [ ] Registry findings remain read-only in tests, UI, and planner behavior.
- [ ] Plugins have no deletion authority.
- [ ] Large scan behavior streams results and supports cancellation.
- [ ] `.venv`, `build/`, `dist/`, logs, and caches remain untracked.
