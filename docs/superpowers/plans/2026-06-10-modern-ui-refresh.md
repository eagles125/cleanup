# Modern UI Refresh Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a modern PySide6 shell with a deep-blue left navigation and a mixed dashboard overview while preserving the existing scan-confirm-clean-log workflow.

**Architecture:** Add a focused `OverviewPanel` for dashboard metrics and action signals, keep `ResultsPanel`, `StrategyPanel`, and `LogPanel` as reusable content pages, and let `MainWindow` coordinate navigation and data refresh. Styling lives in a small `theme.py` QSS helper so behavior code stays readable.

**Tech Stack:** Python 3.12, PySide6 Widgets, pytest-qt, ruff, PyInstaller.

---

### Task 1: Add Modern Shell Regression Tests

**Files:**
- Modify: `tests/ui/test_log_panel.py`
- Create: `tests/ui/test_main_window_modern_shell.py`

- [ ] **Step 1: Write tests for the new shell**

Create tests that assert the main window has `overviewNavButton`, `resultsNavButton`, `strategyNavButton`, `logNavButton`, defaults to the overview page, and can navigate to the existing log table.

- [ ] **Step 2: Run tests and verify failure**

Run: `uv run pytest tests/ui/test_main_window_modern_shell.py tests/ui/test_log_panel.py -q`

Expected: tests fail because the current window still uses `QTabWidget` and has no modern nav buttons.

### Task 2: Add Overview Panel Tests

**Files:**
- Create: `tests/ui/test_overview_panel.py`
- Create: `src/cleanup_assistant/ui/overview_panel.py`

- [ ] **Step 1: Write tests for metrics and actions**

Assert that `OverviewPanel` displays total bytes, finding count, selected count, review count, emits `start_scan_requested`, and emits `run_cleanup_requested`.

- [ ] **Step 2: Run tests and verify failure**

Run: `uv run pytest tests/ui/test_overview_panel.py -q`

Expected: import failure until `OverviewPanel` is implemented.

### Task 3: Implement Overview Panel

**Files:**
- Create: `src/cleanup_assistant/ui/overview_panel.py`

- [ ] **Step 1: Implement `OverviewSummary` and `OverviewPanel`**

`OverviewPanel` exposes `set_summary(summary)` and `set_recent_log_text(text)`, has object names for metric labels and action buttons, and emits action signals.

- [ ] **Step 2: Run overview tests**

Run: `uv run pytest tests/ui/test_overview_panel.py -q`

Expected: all overview tests pass.

### Task 4: Expose Result Summaries

**Files:**
- Modify: `src/cleanup_assistant/ui/results_panel.py`
- Test: `tests/ui/test_results_panel.py`

- [ ] **Step 1: Add failing result summary test**

Extend results panel tests to assert `summary()` returns total count, selected count, total bytes, selected bytes, and review count.

- [ ] **Step 2: Implement summary and signal**

Add `summary_changed = Signal()` and a `summary()` method. Emit after `set_findings`, filtering, selection changes, and removal.

- [ ] **Step 3: Run result panel tests**

Run: `uv run pytest tests/ui/test_results_panel.py tests/ui/test_results_tree_model.py -q`

Expected: all pass.

### Task 5: Replace Tabs With Modern Shell

**Files:**
- Modify: `src/cleanup_assistant/ui/main_window.py`
- Create: `src/cleanup_assistant/ui/theme.py`
- Modify: `tests/ui/test_main_window_modern_shell.py`
- Modify: `tests/ui/test_log_panel.py`

- [ ] **Step 1: Implement shell structure**

Use left navigation buttons and a `QStackedWidget`. Keep `self.overview_panel`, `self.results_panel`, `self.strategy_panel`, and `self.log_panel` accessible for existing tests and workflow code.

- [ ] **Step 2: Apply QSS theme**

Add `modern_theme_qss()` and apply it in `MainWindow.__init__`.

- [ ] **Step 3: Wire overview actions**

Connect overview start/cleanup actions to the same `start_scan` and `run_cleanup` methods.

- [ ] **Step 4: Run shell and workflow tests**

Run: `uv run pytest tests/ui/test_main_window_modern_shell.py tests/ui/test_main_window_scan.py tests/ui/test_cleanup_confirmation.py tests/ui/test_log_panel.py -q`

Expected: all pass.

### Task 6: Verification, Packaging, and Commit

**Files:**
- All changed files

- [ ] **Step 1: Run lint**

Run: `uv run ruff check src tests`

Expected: `All checks passed!`

- [ ] **Step 2: Run full test suite**

Run: `uv run pytest -q`

Expected: all tests pass.

- [ ] **Step 3: Package**

Run: `.\scripts\package.ps1 -Clean`

Expected: exit code 0 and `dist\CleanupAssistant\CleanupAssistant.exe` updated.

- [ ] **Step 4: Launch packaged app**

Stop existing `CleanupAssistant` process, start the new exe, and confirm the process path points to `dist\CleanupAssistant\CleanupAssistant.exe`.

- [ ] **Step 5: Commit**

Run:

```powershell
git add -- docs/superpowers/specs/2026-06-10-modern-ui-refresh-design.md docs/superpowers/plans/2026-06-10-modern-ui-refresh.md src tests
git commit -m "feat: modernize main window shell"
```
