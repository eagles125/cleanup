# Tasks: Windows Cleanup Assistant

**Input**: Design documents from `specs/001-windows-cleanup-assistant/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`

**Tests**: Required by the project constitution. Test tasks appear before implementation tasks for each story.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Initialize the Python project, developer commands, and package layout.

- [ ] T001 Create Python project metadata with Python 3.12, PySide6, platformdirs, pytest, pytest-qt, pytest-benchmark, ruff, mypy, and PyInstaller dependencies in pyproject.toml
- [ ] T002 Create package directories and `__init__.py` files under src/cleanup_assistant/
- [ ] T003 [P] Create test directories under tests/unit/, tests/integration/, tests/ui/, and tests/performance/
- [ ] T004 [P] Create uv-based developer test command in scripts/test.ps1
- [ ] T005 [P] Create uv-based application launcher in scripts/dev.ps1
- [ ] T006 [P] Create PyInstaller packaging command in scripts/package.ps1
- [ ] T007 [P] Create empty application icon placeholder or resource note in src/cleanup_assistant/resources/app.ico

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core contracts, models, safety rules, logging, and worker infrastructure required by all stories.

**CRITICAL**: No user story work can begin until this phase is complete.

- [ ] T008 [P] Write model tests for safety classes, candidates, plans, and run logs in tests/unit/test_models.py
- [ ] T009 [P] Write plugin contract safety tests in tests/unit/test_plugin_contract.py
- [ ] T010 [P] Write policy filtering tests for default selection and read-only exclusion in tests/unit/test_policy.py
- [ ] T011 [P] Write cleanup planner tests that reject registry and read-only findings in tests/unit/test_planner.py
- [ ] T012 [P] Write execution result logging tests in tests/unit/test_executor.py
- [ ] T013 Implement slotted dataclass domain models in src/cleanup_assistant/core/models.py
- [ ] T014 Implement safety class helpers and ordering in src/cleanup_assistant/core/safety.py
- [ ] T015 Implement plugin protocol and scan context in src/cleanup_assistant/plugins/contract.py
- [ ] T016 Implement cleanup strategy policy filtering in src/cleanup_assistant/core/policy.py
- [ ] T017 Implement cleanup plan validation in src/cleanup_assistant/core/planner.py
- [ ] T018 Implement safe file deletion executor with item-level outcomes in src/cleanup_assistant/core/executor.py
- [ ] T019 Implement JSON Lines logging store in src/cleanup_assistant/core/logging_store.py
- [ ] T020 Implement Windows-aware app data and safe path helpers in src/cleanup_assistant/core/paths.py
- [ ] T021 Implement default strategy values in src/cleanup_assistant/config/defaults.py
- [ ] T022 Implement JSON strategy persistence in src/cleanup_assistant/config/store.py
- [ ] T023 Implement plugin loader with failure isolation in src/cleanup_assistant/plugins/loader.py
- [ ] T024 Implement Qt worker cancellation token and batched signal helpers in src/cleanup_assistant/ui/workers.py
- [ ] T025 Run foundational checks with uv run pytest tests/unit -v and uv run ruff check .

**Checkpoint**: Foundation ready; user stories can now be implemented.

---

## Phase 3: User Story 1 - Configure Cleanup Strategy (Priority: P1)

**Goal**: Users can review, edit, save, and reuse cleanup strategy settings.

**Independent Test**: Change settings, save, reload, and verify policy uses the selected categories, risk threshold, preview-only mode, and recent-file protection.

### Tests for User Story 1

- [ ] T026 [P] [US1] Write strategy persistence tests in tests/unit/test_strategy_store.py
- [ ] T027 [P] [US1] Write strategy panel UI smoke test in tests/ui/test_strategy_panel.py
- [ ] T028 [US1] Run US1 tests and confirm they fail before implementation with uv run pytest tests/unit/test_strategy_store.py tests/ui/test_strategy_panel.py -v

### Implementation for User Story 1

- [ ] T029 [US1] Implement strategy serialization validation in src/cleanup_assistant/config/store.py
- [ ] T030 [US1] Implement StrategyPanel controls in src/cleanup_assistant/ui/strategy_panel.py
- [ ] T031 [US1] Implement UI model adapters for strategy state in src/cleanup_assistant/ui/models.py
- [ ] T032 [US1] Integrate strategy panel into main window in src/cleanup_assistant/ui/main_window.py
- [ ] T033 [US1] Add application entry point that loads and saves strategy in src/cleanup_assistant/app.py
- [ ] T034 [US1] Run US1 verification with uv run pytest tests/unit/test_strategy_store.py tests/ui/test_strategy_panel.py -v

**Checkpoint**: Strategy configuration works independently.

---

## Phase 4: User Story 2 - Scan and Review Categorized Findings (Priority: P1)

**Goal**: Users can scan enabled categories, see streaming categorized results, filter findings, and cancel scans safely.

**Independent Test**: Scan temporary fixture data and verify grouped results, read-only registry findings, streaming behavior, and cancellation.

### Tests for User Story 2

- [ ] T035 [P] [US2] Write built-in plugin scan tests in tests/integration/test_builtin_plugins.py
- [ ] T036 [P] [US2] Write scan workflow integration test in tests/integration/test_scan_workflow.py
- [ ] T037 [P] [US2] Write large scan streaming and cancellation benchmark in tests/performance/test_large_scan.py
- [ ] T038 [P] [US2] Write results panel UI smoke test in tests/ui/test_results_panel.py
- [ ] T039 [US2] Run US2 tests and confirm they fail before implementation with uv run pytest tests/integration/test_builtin_plugins.py tests/integration/test_scan_workflow.py tests/performance/test_large_scan.py tests/ui/test_results_panel.py -v

### Implementation for User Story 2

- [ ] T040 [P] [US2] Implement Windows and user temporary file plugin in src/cleanup_assistant/plugins/builtins/temp_files.py
- [ ] T041 [P] [US2] Implement Recycle Bin discovery plugin in src/cleanup_assistant/plugins/builtins/recycle_bin.py
- [ ] T042 [P] [US2] Implement browser cache plugin in src/cleanup_assistant/plugins/builtins/browser_cache.py
- [ ] T043 [P] [US2] Implement application cache plugin in src/cleanup_assistant/plugins/builtins/app_cache.py
- [ ] T044 [P] [US2] Implement logs plugin in src/cleanup_assistant/plugins/builtins/logs.py
- [ ] T045 [P] [US2] Implement crash dumps plugin in src/cleanup_assistant/plugins/builtins/crash_dumps.py
- [ ] T046 [P] [US2] Implement update leftovers plugin in src/cleanup_assistant/plugins/builtins/update_leftovers.py
- [ ] T047 [P] [US2] Implement installer cache plugin in src/cleanup_assistant/plugins/builtins/installer_cache.py
- [ ] T048 [P] [US2] Implement thumbnail cache plugin in src/cleanup_assistant/plugins/builtins/thumbnails.py
- [ ] T049 [P] [US2] Implement read-only registry findings plugin in src/cleanup_assistant/plugins/registry.py
- [ ] T050 [US2] Implement scan orchestration worker with batched streaming in src/cleanup_assistant/ui/workers.py
- [ ] T051 [US2] Implement result table and filters in src/cleanup_assistant/ui/results_panel.py
- [ ] T052 [US2] Integrate scan actions, progress, cancellation, and results into src/cleanup_assistant/ui/main_window.py
- [ ] T053 [US2] Run US2 verification with uv run pytest tests/integration/test_builtin_plugins.py tests/integration/test_scan_workflow.py tests/performance/test_large_scan.py tests/ui/test_results_panel.py -v

**Checkpoint**: Scan and review workflow works independently without deletion.

---

## Phase 5: User Story 3 - Confirm and Execute Safe File Cleanup (Priority: P2)

**Goal**: Users can confirm and execute deletion of approved file findings only.

**Independent Test**: Create disposable files, scan them, select safe findings, confirm cleanup, and verify only approved files are deleted while read-only findings are excluded.

### Tests for User Story 3

- [ ] T054 [P] [US3] Write scan-plan-confirm-execute-log integration test in tests/integration/test_scan_plan_execute_log.py
- [ ] T055 [P] [US3] Write cleanup confirmation UI smoke test in tests/ui/test_cleanup_confirmation.py
- [ ] T056 [US3] Run US3 tests and confirm they fail before implementation with uv run pytest tests/integration/test_scan_plan_execute_log.py tests/ui/test_cleanup_confirmation.py -v

### Implementation for User Story 3

- [ ] T057 [US3] Implement cleanup confirmation dialog in src/cleanup_assistant/ui/main_window.py
- [ ] T058 [US3] Implement cleanup execution worker with cancellation support in src/cleanup_assistant/ui/workers.py
- [ ] T059 [US3] Connect planner, executor, progress, and final summary in src/cleanup_assistant/ui/main_window.py
- [ ] T060 [US3] Add Recycle Bin cleanup execution adapter guarded by confirmation in src/cleanup_assistant/core/executor.py
- [ ] T061 [US3] Run US3 verification with uv run pytest tests/integration/test_scan_plan_execute_log.py tests/ui/test_cleanup_confirmation.py -v

**Checkpoint**: Confirmed cleanup deletes only eligible approved items.

---

## Phase 6: User Story 4 - Review Cleanup Logs and Outcomes (Priority: P2)

**Goal**: Users can review scan and cleanup history, totals, failures, skipped items, and log locations.

**Independent Test**: Run scan and cleanup flows, open history, and verify accurate completed/skipped/failed totals.

### Tests for User Story 4

- [ ] T062 [P] [US4] Write run log store tests in tests/unit/test_logging_store.py
- [ ] T063 [P] [US4] Write log panel UI smoke test in tests/ui/test_log_panel.py
- [ ] T064 [US4] Run US4 tests and confirm they fail before implementation with uv run pytest tests/unit/test_logging_store.py tests/ui/test_log_panel.py -v

### Implementation for User Story 4

- [ ] T065 [US4] Extend logging store query and summary helpers in src/cleanup_assistant/core/logging_store.py
- [ ] T066 [US4] Implement log history panel in src/cleanup_assistant/ui/log_panel.py
- [ ] T067 [US4] Integrate log panel into main window navigation in src/cleanup_assistant/ui/main_window.py
- [ ] T068 [US4] Run US4 verification with uv run pytest tests/unit/test_logging_store.py tests/ui/test_log_panel.py -v

**Checkpoint**: Logs and outcomes are visible and explain partial failures.

---

## Phase 7: User Story 5 - Extend Cleanup Coverage Safely (Priority: P3)

**Goal**: Maintainers can add cleanup categories through plugin rules without changing deletion behavior.

**Independent Test**: Add a sample plugin and verify it appears in strategy and scan results while remaining unable to delete directly.

### Tests for User Story 5

- [ ] T069 [P] [US5] Write sample extension loading test in tests/integration/test_plugin_extension.py
- [ ] T070 [P] [US5] Write plugin contract documentation test in tests/unit/test_plugin_contract_docs.py
- [ ] T071 [US5] Run US5 tests and confirm they fail before implementation with uv run pytest tests/integration/test_plugin_extension.py tests/unit/test_plugin_contract_docs.py -v

### Implementation for User Story 5

- [ ] T072 [US5] Implement extension discovery path support in src/cleanup_assistant/plugins/loader.py
- [ ] T073 [US5] Add sample safe cache plugin fixture in tests/fixtures/plugins/sample_cache_plugin.py
- [ ] T074 [US5] Document plugin authoring rules in docs/plugins.md
- [ ] T075 [US5] Run US5 verification with uv run pytest tests/integration/test_plugin_extension.py tests/unit/test_plugin_contract_docs.py -v

**Checkpoint**: Extension path works without expanding plugin authority.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: Project hardening, packaging, documentation, and full verification.

- [ ] T076 [P] Update README with setup, scan safety model, and packaging instructions in README.md
- [ ] T077 [P] Add user-facing safety notes and registry read-only policy in docs/safety.md
- [ ] T078 [P] Add performance tuning notes for plugin authors in docs/performance.md
- [ ] T079 Run full static checks with uv run ruff format --check . and uv run ruff check .
- [ ] T080 Run full type checks with uv run mypy src
- [ ] T081 Run full test suite with uv run pytest -v
- [ ] T082 Run performance suite with uv run pytest tests/performance -v
- [ ] T083 Run quickstart validation from specs/001-windows-cleanup-assistant/quickstart.md
- [ ] T084 Build Windows distributable with scripts/package.ps1
- [ ] T085 Verify Git status excludes .venv, build outputs, logs, and local caches with git status --short --branch

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies.
- **Foundational (Phase 2)**: Depends on Setup and blocks all user stories.
- **US1 and US2 (P1)**: Depend on Foundational and can be implemented independently.
- **US3 (P2)**: Depends on US2 scan results and Foundational planner/executor.
- **US4 (P2)**: Depends on Foundational logging and can integrate after US2 or US3.
- **US5 (P3)**: Depends on Foundational plugin loader and can be implemented after US2 proves built-in plugin behavior.
- **Polish**: Depends on selected user stories being complete.

### User Story Dependencies

- **US1**: No dependency on other stories after Foundational.
- **US2**: No dependency on other stories after Foundational.
- **US3**: Depends on US2 because cleanup starts from scan findings.
- **US4**: Uses logs from scan and cleanup; can start after Foundational but is most useful after US2.
- **US5**: Depends on plugin contract and loader from Foundational, plus scan integration from US2.

### Parallel Opportunities

- T003-T007 can run in parallel after T001.
- T008-T012 can run in parallel.
- T040-T049 can run in parallel because each built-in plugin is isolated.
- UI panel tests and core service tests can run in parallel when they touch different files.
- US1 and US2 can proceed in parallel after Foundational.

## Parallel Example: User Story 2

```text
Task: "Implement Windows and user temporary file plugin in src/cleanup_assistant/plugins/builtins/temp_files.py"
Task: "Implement browser cache plugin in src/cleanup_assistant/plugins/builtins/browser_cache.py"
Task: "Implement read-only registry findings plugin in src/cleanup_assistant/plugins/registry.py"
Task: "Write results panel UI smoke test in tests/ui/test_results_panel.py"
```

## Implementation Strategy

### MVP First

1. Complete Phase 1 and Phase 2.
2. Complete US1 and US2.
3. Validate users can configure strategy, scan broad categories, review results,
   cancel scans, and verify registry findings are read-only.
4. Stop and demo the scan-only safety workflow before enabling cleanup execution.

### Incremental Delivery

1. Add US3 for confirmed file cleanup.
2. Add US4 for history and diagnostics.
3. Add US5 for externalized cleanup category extension.
4. Complete polish, packaging, and full quality gates.
