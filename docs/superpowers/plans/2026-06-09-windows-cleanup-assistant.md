# Windows 清理助手实施计划

> **给 agent 执行者**：必须使用 superpowers:subagent-driven-development（推荐）或 superpowers:executing-plans 按任务执行。本计划中的步骤使用 checkbox（`- [ ]`）用于跟踪。

**目标**：构建安全、插件化的 Windows 桌面清理助手，支持策略配置、扫描/审查、确认式清理、日志、扩展能力和性能优先的 Python 实现。

**架构**：使用单一 Python 包，并在核心领域模型、插件发现、策略、清理计划/执行、日志、配置和 PySide6 UI 之间保持严格边界。插件只发现和分类候选项；核心 executor 在用户确认后负责破坏性操作。

**技术栈**：Python 3.12、uv、`.venv`、PySide6/Qt Widgets、PyInstaller、pytest、pytest-qt、pytest-benchmark、ruff、mypy。

---

## 事实来源

执行时按以下文档顺序读取：

- `specs/001-windows-cleanup-assistant/spec.md`
- `specs/001-windows-cleanup-assistant/plan.md`
- `specs/001-windows-cleanup-assistant/tasks.md`
- `specs/001-windows-cleanup-assistant/contracts/plugin-contract.md`
- `specs/001-windows-cleanup-assistant/contracts/strategy-contract.md`
- `specs/001-windows-cleanup-assistant/contracts/ui-workflow-contract.md`
- `.specify/memory/constitution.md`

## 文件结构

创建和修改 `specs/001-windows-cleanup-assistant/plan.md` 中列出的文件。保持以下边界：

- `src/cleanup_assistant/core/`：与 UI 无关的领域、策略、计划、执行、日志和路径辅助。
- `src/cleanup_assistant/plugins/`：插件契约、加载器、内置清理规则和只读注册表发现项。
- `src/cleanup_assistant/config/`：默认值和本地策略持久化。
- `src/cleanup_assistant/ui/`：PySide6 窗口、面板、表格模型和可取消 worker。
- `tests/`：单元、集成、UI 冒烟和性能门禁。

## 执行检查点

### 任务组 1：Setup 与 Foundation

**文件**：`pyproject.toml`、`scripts/*.ps1`、`src/cleanup_assistant/**`、`tests/**`

- [ ] 执行 `specs/001-windows-cleanup-assistant/tasks.md` 中 T001-T025。
- [ ] T008-T012 必须先写测试再实现。
- [ ] 验证基础行为：

```powershell
uv run pytest tests/unit -v
uv run ruff check .
```

- [ ] 提交：

```powershell
git add pyproject.toml scripts src tests
git commit -m "feat: add cleanup assistant foundation"
```

### 任务组 2：策略配置

**文件**：`src/cleanup_assistant/config/store.py`、`src/cleanup_assistant/ui/strategy_panel.py`、`src/cleanup_assistant/ui/models.py`、`src/cleanup_assistant/ui/main_window.py`、`src/cleanup_assistant/app.py`

- [ ] 执行 T026-T034。
- [ ] 确认测试在实现前失败。
- [ ] 验证：

```powershell
uv run pytest tests/unit/test_strategy_store.py tests/ui/test_strategy_panel.py -v
```

- [ ] 提交：

```powershell
git add src tests
git commit -m "feat: add cleanup strategy configuration"
```

### 任务组 3：扫描与审查

**文件**：`src/cleanup_assistant/plugins/**`、`src/cleanup_assistant/ui/workers.py`、`src/cleanup_assistant/ui/results_panel.py`、`src/cleanup_assistant/ui/main_window.py`

- [ ] 执行 T035-T053。
- [ ] 插件发现必须使用可取消的流式 iterable。
- [ ] 注册表发现项必须保持只读。
- [ ] 验证：

```powershell
uv run pytest tests/integration/test_builtin_plugins.py tests/integration/test_scan_workflow.py tests/performance/test_large_scan.py tests/ui/test_results_panel.py -v
```

- [ ] 提交：

```powershell
git add src tests
git commit -m "feat: add streaming scan and review workflow"
```

### 任务组 4：确认式清理执行

**文件**：`src/cleanup_assistant/core/executor.py`、`src/cleanup_assistant/ui/workers.py`、`src/cleanup_assistant/ui/main_window.py`

- [ ] 执行 T054-T061。
- [ ] 确保清理计划拒绝注册表和只读发现项。
- [ ] 验证：

```powershell
uv run pytest tests/integration/test_scan_plan_execute_log.py tests/ui/test_cleanup_confirmation.py -v
```

- [ ] 提交：

```powershell
git add src tests
git commit -m "feat: add confirmed file cleanup execution"
```

### 任务组 5：日志、扩展支持与收尾

**文件**：`src/cleanup_assistant/core/logging_store.py`、`src/cleanup_assistant/ui/log_panel.py`、`src/cleanup_assistant/plugins/loader.py`、`docs/*.md`、`README.md`

- [ ] 执行 T062-T085。
- [ ] 验证：

```powershell
uv run ruff format --check .
uv run ruff check .
uv run mypy src
uv run pytest -v
uv run pytest tests/performance -v
.\\scripts\\package.ps1
git status --short --branch
```

- [ ] 提交：

```powershell
git add README.md docs src tests scripts
git commit -m "feat: add logs extensions packaging and verification"
```

## 自检

- [ ] `spec.md` 中每个 FR 至少映射到 `tasks.md` 中一个任务。
- [ ] 注册表发现项在测试、UI 和 planner 行为中保持只读。
- [ ] 插件没有删除权限。
- [ ] 大扫描可以流式产出结果并支持取消。
- [ ] `.venv`、`build/`、`dist/`、日志和缓存保持未跟踪。
