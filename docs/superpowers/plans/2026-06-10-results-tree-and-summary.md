# Results Tree And Summary Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将结果页改造为分类树、详情面板、扫描汇总和已选汇总，并修复搜索体验。

**Architecture:** 将结果页数据处理拆到 `cleanup_assistant.ui.results_models`，用可测试的纯 Python 汇总与过滤函数支撑 Qt 模型。`ResultsPanel` 只负责布局、信号连接、对外 `selected_findings()` 和与主窗口的兼容接口。

**Tech Stack:** Python 3.12、PySide6/Qt Widgets、pytest、pytest-qt、ruff、PyInstaller。

---

### Task 1: 汇总与格式化模型

**Files:**
- Create: `src/cleanup_assistant/ui/results_models.py`
- Test: `tests/unit/test_results_models.py`

- [ ] **Step 1: Write failing tests for category summaries**

覆盖：
- 按类别统计文件个数、目录个数、只读项数、总项数、预计大小。
- 已选汇总只统计 selected ids 中的可清理文件/目录/回收站项。
- `None` 大小按 0 汇总。
- 注册表只读项不进入已选汇总。

- [ ] **Step 2: Run tests and verify RED**

Run: `uv run pytest tests/unit/test_results_models.py -q`
Expected: import or assertion failure because module is not implemented.

- [ ] **Step 3: Implement minimal summary model**

Create:
- `CategorySummary`
- `category_label(category_id: str) -> str`
- `format_size(bytes_value: int) -> str`
- `is_cleanable_finding(finding: CleanupFinding) -> bool`
- `build_category_summaries(findings, selected_ids) -> tuple[CategorySummary, ...]`

- [ ] **Step 4: Run tests and verify GREEN**

Run: `uv run pytest tests/unit/test_results_models.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

Commit message: `feat: add results summary model`

### Task 2: 多关键词搜索过滤

**Files:**
- Modify: `src/cleanup_assistant/ui/results_models.py`
- Test: `tests/unit/test_results_models.py`

- [ ] **Step 1: Write failing tests for search**

覆盖：
- 多关键词 AND 匹配。
- 匹配字段包含名称、路径、分类 ID、分类中文名、风险、建议、证据。
- 空搜索返回全部结果。

- [ ] **Step 2: Run tests and verify RED**

Run: `uv run pytest tests/unit/test_results_models.py::test_filter_findings_uses_multi_keyword_and_matching -q`
Expected: FAIL because filtering function is not implemented.

- [ ] **Step 3: Implement filtering**

Add `filter_findings(findings, query)`.

- [ ] **Step 4: Run tests and verify GREEN**

Run: `uv run pytest tests/unit/test_results_models.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

Commit message: `feat: add results search filtering`

### Task 3: 分类树 Qt 模型

**Files:**
- Modify: `src/cleanup_assistant/ui/results_models.py`
- Test: `tests/ui/test_results_tree_model.py`

- [ ] **Step 1: Write failing Qt model tests**

覆盖：
- 顶层为类别节点，子层为发现项。
- 类别节点 DisplayRole 包含分类名、数量和大小。
- 分类节点支持批量勾选可清理子项。
- 子项支持逐项勾选。
- 只读项 CheckStateRole 返回 None，setData 返回 False。
- 分类节点能显示 PartiallyChecked。

- [ ] **Step 2: Run tests and verify RED**

Run: `uv run pytest tests/ui/test_results_tree_model.py -q`
Expected: FAIL because `ResultsTreeModel` is missing.

- [ ] **Step 3: Implement `ResultsTreeModel`**

Implement:
- `set_findings(findings)`
- `set_filter_text(query)`
- `selected_findings()`
- `select_all_cleanable()`
- `clear_selection()`
- `finding_for_index(index)`
- `summary_for_index(index)`

- [ ] **Step 4: Run tests and verify GREEN**

Run: `uv run pytest tests/ui/test_results_tree_model.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

Commit message: `feat: add categorized results tree model`

### Task 4: 汇总表 Qt 模型

**Files:**
- Modify: `src/cleanup_assistant/ui/results_models.py`
- Test: `tests/ui/test_summary_table_model.py`

- [ ] **Step 1: Write failing summary table tests**

覆盖扫描汇总表与已选汇总表列：
- 分类
- 文件个数 / 已选文件个数
- 目录个数 / 已选目录个数
- 总项数 / 已选总项数
- 预计大小 / 已选预计释放大小
- 只读项数仅扫描汇总展示。

- [ ] **Step 2: Run tests and verify RED**

Run: `uv run pytest tests/ui/test_summary_table_model.py -q`
Expected: FAIL because model is missing.

- [ ] **Step 3: Implement `SummaryTableModel`**

Support two modes:
- `scan`
- `selected`

- [ ] **Step 4: Run tests and verify GREEN**

Run: `uv run pytest tests/ui/test_summary_table_model.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

Commit message: `feat: add result summary table models`

### Task 5: ResultsPanel 布局改造

**Files:**
- Modify: `src/cleanup_assistant/ui/results_panel.py`
- Modify: `tests/ui/test_results_panel.py`

- [ ] **Step 1: Update failing UI tests**

将旧表格断言迁移到：
- `resultsTree`
- `scanSummaryTable`
- `selectedSummaryTable`
- `selectionSummaryLabel`
- `findingDetailsLabel`

保留对 `selected_findings()`、搜索、选择、清空和只读项不可选的验证。

- [ ] **Step 2: Run tests and verify RED**

Run: `uv run pytest tests/ui/test_results_panel.py -q`
Expected: FAIL because panel still uses table layout.

- [ ] **Step 3: Implement panel layout**

Use:
- `QTreeView` for category tree.
- two `QTableView` widgets for summaries.
- right-side `QLabel` for details.
- `QSplitter` or `QHBoxLayout` for tree/detail area.

Keep object names stable:
- `resultsSearchLineEdit`
- `resultsTree`
- `scanSummaryTable`
- `selectedSummaryTable`
- `selectionSummaryLabel`
- `findingDetailsLabel`
- `scanProgressBar`
- `cancelScanButton`
- `selectAllResultsButton`
- `clearResultsSelectionButton`

- [ ] **Step 4: Run tests and verify GREEN**

Run: `uv run pytest tests/ui/test_results_panel.py tests/ui/test_cleanup_confirmation.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

Commit message: `feat: redesign results panel as categorized review`

### Task 6: 主流程回归与打包

**Files:**
- Modify as needed: `src/cleanup_assistant/ui/main_window.py`
- Test: existing UI and integration tests

- [ ] **Step 1: Run full test suite**

Run: `uv run pytest -q`
Expected: PASS.

- [ ] **Step 2: Run lint**

Run: `uv run ruff check src tests`
Expected: PASS.

- [ ] **Step 3: Package application**

Run: `.\scripts\package.ps1 -Clean`
Expected: `dist\CleanupAssistant\CleanupAssistant.exe` updated.

- [ ] **Step 4: Launch packaged app**

Run packaged exe and verify process title `Windows 清理助手`.

- [ ] **Step 5: Commit packaging/verification adjustments if any**

Commit only if code or docs changed after Task 5.

### Task 7: 树节点直接点击选择修复

**Files:**
- Modify: `src/cleanup_assistant/ui/results_panel.py`
- Modify: `tests/ui/test_results_panel.py`

- [ ] **Step 1: Write failing UI test**

覆盖：
- 用户直接点击可清理子项所在行时，可以选中或取消该子项。
- 用户直接点击可清理分类行时，可以批量选中或取消该分类。
- 用户直接点击只读注册表项时，不会进入已选清理项。

- [ ] **Step 2: Run test and verify RED**

Run: `uv run pytest tests/ui/test_results_panel.py::test_results_panel_toggles_selection_when_tree_rows_are_clicked -q`
Expected: FAIL because the current tree only toggles when the native checkbox indicator is hit.

- [ ] **Step 3: Implement row-click toggling**

Add a small `QTreeView` subclass or event handler in `results_panel.py` that toggles CheckStateRole
when the clicked index supports checking. Native checkbox clicks must not double-toggle.

- [ ] **Step 4: Run UI regression**

Run: `uv run pytest tests/ui/test_results_panel.py tests/ui/test_results_tree_model.py -q`
Expected: PASS.

- [ ] **Step 5: Run full validation, package, launch, and commit**

Run:
- `uv run pytest -q`
- `uv run ruff check src tests`
- `.\scripts\package.ps1 -Clean`

Expected: all pass; packaged app launches with title `Windows 清理助手`.
