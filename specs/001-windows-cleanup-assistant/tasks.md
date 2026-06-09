# 任务清单：Windows 清理助手

**输入**：`specs/001-windows-cleanup-assistant/` 下的设计文档

**前置文档**：`plan.md`、`spec.md`、`research.md`、`data-model.md`、`contracts/`、`quickstart.md`

**测试**：项目宪章要求测试。每个用户故事的测试任务位于实现任务之前。

**组织方式**：任务按用户故事分组，以便独立实现和验证。

## Phase 1：Setup（共享基础设施）

**目的**：初始化 Python 项目、开发命令和包结构。

- [X] T001 在 pyproject.toml 中创建 Python 3.12 项目元数据，并配置 PySide6、platformdirs、pytest、pytest-qt、pytest-benchmark、ruff、mypy、PyInstaller 依赖
- [X] T002 在 src/cleanup_assistant/ 下创建包目录和 `__init__.py` 文件
- [X] T003 [P] 在 tests/unit/、tests/integration/、tests/ui/、tests/performance/ 下创建测试目录
- [X] T004 [P] 在 scripts/test.ps1 中创建基于 uv 的开发测试命令
- [X] T005 [P] 在 scripts/dev.ps1 中创建基于 uv 的应用启动命令
- [X] T006 [P] 在 scripts/package.ps1 中创建 PyInstaller 打包命令
- [X] T007 [P] 在 src/cleanup_assistant/resources/app.ico 中创建空应用图标占位或资源说明

---

## Phase 2：Foundational（阻塞性基础）

**目的**：建立所有用户故事依赖的核心契约、模型、安全规则、日志和 worker 基础设施。

**关键约束**：本阶段未完成前，不得开始用户故事实现。

- [X] T008 [P] 在 tests/unit/test_models.py 中编写安全等级、候选项、计划和运行日志模型测试
- [X] T009 [P] 在 tests/unit/test_plugin_contract.py 中编写插件契约安全测试
- [X] T010 [P] 在 tests/unit/test_policy.py 中编写默认选择和只读排除的策略过滤测试
- [X] T011 [P] 在 tests/unit/test_planner.py 中编写拒绝注册表和只读发现项的清理计划测试
- [X] T012 [P] 在 tests/unit/test_executor.py 中编写执行结果日志测试
- [X] T013 在 src/cleanup_assistant/core/models.py 中实现带 slots 的 dataclass 领域模型
- [X] T014 在 src/cleanup_assistant/core/safety.py 中实现安全等级辅助函数和排序
- [X] T015 在 src/cleanup_assistant/plugins/contract.py 中实现插件协议和扫描上下文
- [X] T016 在 src/cleanup_assistant/core/policy.py 中实现清理策略过滤
- [X] T017 在 src/cleanup_assistant/core/planner.py 中实现清理计划验证
- [X] T018 在 src/cleanup_assistant/core/executor.py 中实现安全文件删除执行器和单项结果
- [X] T019 在 src/cleanup_assistant/core/logging_store.py 中实现 JSON Lines 日志存储
- [X] T020 在 src/cleanup_assistant/core/paths.py 中实现 Windows 感知的应用数据和安全路径辅助
- [X] T021 在 src/cleanup_assistant/config/defaults.py 中实现默认策略值
- [X] T022 在 src/cleanup_assistant/config/store.py 中实现 JSON 策略持久化
- [X] T023 在 src/cleanup_assistant/plugins/loader.py 中实现带失败隔离的插件加载器
- [X] T024 在 src/cleanup_assistant/ui/workers.py 中实现 Qt worker 取消 token 和批量 signal 辅助
- [X] T025 运行基础检查：uv run pytest tests/unit -v 和 uv run ruff check .

**检查点**：基础层可用后，用户故事可以开始实现。

---

## Phase 3：用户故事 1 - 配置清理策略（优先级：P1）

**目标**：用户可以查看、编辑、保存并复用清理策略设置。

**独立测试**：修改设置、保存、重新加载，并验证策略使用选中类别、风险阈值、仅预览模式和近期文件保护。

### 用户故事 1 测试

- [X] T026 [P] [US1] 在 tests/unit/test_strategy_store.py 中编写策略持久化测试
- [X] T027 [P] [US1] 在 tests/ui/test_strategy_panel.py 中编写策略面板 UI 冒烟测试
- [X] T028 [US1] 运行 US1 测试并确认实现前失败：uv run pytest tests/unit/test_strategy_store.py tests/ui/test_strategy_panel.py -v

### 用户故事 1 实现

- [X] T029 [US1] 在 src/cleanup_assistant/config/store.py 中实现策略序列化验证
- [X] T030 [US1] 在 src/cleanup_assistant/ui/strategy_panel.py 中实现 StrategyPanel 控件
- [X] T031 [US1] 在 src/cleanup_assistant/ui/models.py 中实现策略状态 UI 适配模型
- [X] T032 [US1] 在 src/cleanup_assistant/ui/main_window.py 中集成策略面板
- [X] T033 [US1] 在 src/cleanup_assistant/app.py 中添加加载和保存策略的应用入口
- [X] T034 [US1] 运行 US1 验证：uv run pytest tests/unit/test_strategy_store.py tests/ui/test_strategy_panel.py -v

**检查点**：策略配置可以独立工作。

---

## Phase 4：用户故事 2 - 扫描并审查分类发现项（优先级：P1）

**目标**：用户可以扫描启用类别、看到流式分类结果、过滤发现项并安全取消扫描。

**独立测试**：扫描临时 fixture 数据并验证分组结果、只读注册表发现项、流式行为和取消。

### 用户故事 2 测试

- [ ] T035 [P] [US2] 在 tests/integration/test_builtin_plugins.py 中编写内置插件扫描测试
- [ ] T036 [P] [US2] 在 tests/integration/test_scan_workflow.py 中编写扫描工作流集成测试
- [ ] T037 [P] [US2] 在 tests/performance/test_large_scan.py 中编写大扫描流式与取消基准测试
- [ ] T038 [P] [US2] 在 tests/ui/test_results_panel.py 中编写结果面板 UI 冒烟测试
- [ ] T039 [US2] 运行 US2 测试并确认实现前失败：uv run pytest tests/integration/test_builtin_plugins.py tests/integration/test_scan_workflow.py tests/performance/test_large_scan.py tests/ui/test_results_panel.py -v

### 用户故事 2 实现

- [ ] T040 [P] [US2] 在 src/cleanup_assistant/plugins/builtins/temp_files.py 中实现 Windows 与用户临时文件插件
- [ ] T041 [P] [US2] 在 src/cleanup_assistant/plugins/builtins/recycle_bin.py 中实现回收站发现插件
- [ ] T042 [P] [US2] 在 src/cleanup_assistant/plugins/builtins/browser_cache.py 中实现浏览器缓存插件
- [ ] T043 [P] [US2] 在 src/cleanup_assistant/plugins/builtins/app_cache.py 中实现应用缓存插件
- [ ] T044 [P] [US2] 在 src/cleanup_assistant/plugins/builtins/logs.py 中实现日志插件
- [ ] T045 [P] [US2] 在 src/cleanup_assistant/plugins/builtins/crash_dumps.py 中实现崩溃转储插件
- [ ] T046 [P] [US2] 在 src/cleanup_assistant/plugins/builtins/update_leftovers.py 中实现更新残留插件
- [ ] T047 [P] [US2] 在 src/cleanup_assistant/plugins/builtins/installer_cache.py 中实现安装器缓存插件
- [ ] T048 [P] [US2] 在 src/cleanup_assistant/plugins/builtins/thumbnails.py 中实现缩略图缓存插件
- [ ] T049 [P] [US2] 在 src/cleanup_assistant/plugins/registry.py 中实现只读注册表发现插件
- [ ] T050 [US2] 在 src/cleanup_assistant/ui/workers.py 中实现带批量流式结果的扫描编排 worker
- [ ] T051 [US2] 在 src/cleanup_assistant/ui/results_panel.py 中实现结果表格和过滤
- [ ] T052 [US2] 在 src/cleanup_assistant/ui/main_window.py 中集成扫描动作、进度、取消和结果
- [ ] T053 [US2] 运行 US2 验证：uv run pytest tests/integration/test_builtin_plugins.py tests/integration/test_scan_workflow.py tests/performance/test_large_scan.py tests/ui/test_results_panel.py -v

**检查点**：扫描和审查工作流可独立工作，尚不包含删除。

---

## Phase 5：用户故事 3 - 确认并执行安全文件清理（优先级：P2）

**目标**：用户可以确认并执行仅限已批准文件发现项的删除。

**独立测试**：创建可丢弃文件、扫描、选择安全发现项、确认清理，并验证只删除已批准文件且排除只读项。

### 用户故事 3 测试

- [ ] T054 [P] [US3] 在 tests/integration/test_scan_plan_execute_log.py 中编写扫描-计划-确认-执行-日志集成测试
- [ ] T055 [P] [US3] 在 tests/ui/test_cleanup_confirmation.py 中编写清理确认 UI 冒烟测试
- [ ] T056 [US3] 运行 US3 测试并确认实现前失败：uv run pytest tests/integration/test_scan_plan_execute_log.py tests/ui/test_cleanup_confirmation.py -v

### 用户故事 3 实现

- [ ] T057 [US3] 在 src/cleanup_assistant/ui/main_window.py 中实现清理确认对话框
- [ ] T058 [US3] 在 src/cleanup_assistant/ui/workers.py 中实现支持取消的清理执行 worker
- [ ] T059 [US3] 在 src/cleanup_assistant/ui/main_window.py 中连接 planner、executor、进度和最终摘要
- [ ] T060 [US3] 在 src/cleanup_assistant/core/executor.py 中添加受确认保护的回收站清理执行适配
- [ ] T061 [US3] 运行 US3 验证：uv run pytest tests/integration/test_scan_plan_execute_log.py tests/ui/test_cleanup_confirmation.py -v

**检查点**：确认后的清理只删除合格且已批准的项目。

---

## Phase 6：用户故事 4 - 查看清理日志与结果（优先级：P2）

**目标**：用户可以查看扫描和清理历史、总计、失败项、跳过项和日志位置。

**独立测试**：运行扫描和清理流程，打开历史，并验证完成/跳过/失败总计准确。

### 用户故事 4 测试

- [ ] T062 [P] [US4] 在 tests/unit/test_logging_store.py 中编写运行日志存储测试
- [ ] T063 [P] [US4] 在 tests/ui/test_log_panel.py 中编写日志面板 UI 冒烟测试
- [ ] T064 [US4] 运行 US4 测试并确认实现前失败：uv run pytest tests/unit/test_logging_store.py tests/ui/test_log_panel.py -v

### 用户故事 4 实现

- [ ] T065 [US4] 在 src/cleanup_assistant/core/logging_store.py 中扩展日志查询和摘要辅助
- [ ] T066 [US4] 在 src/cleanup_assistant/ui/log_panel.py 中实现日志历史面板
- [ ] T067 [US4] 在 src/cleanup_assistant/ui/main_window.py 中把日志面板集成到主窗口导航
- [ ] T068 [US4] 运行 US4 验证：uv run pytest tests/unit/test_logging_store.py tests/ui/test_log_panel.py -v

**检查点**：日志和结果可见，并能解释部分失败。

---

## Phase 7：用户故事 5 - 安全扩展清理覆盖（优先级：P3）

**目标**：维护者可以通过插件规则添加清理类别，而不改变删除行为。

**独立测试**：添加示例插件并验证它出现在策略和扫描结果中，且无法直接删除。

### 用户故事 5 测试

- [ ] T069 [P] [US5] 在 tests/integration/test_plugin_extension.py 中编写示例扩展加载测试
- [ ] T070 [P] [US5] 在 tests/unit/test_plugin_contract_docs.py 中编写插件契约文档测试
- [ ] T071 [US5] 运行 US5 测试并确认实现前失败：uv run pytest tests/integration/test_plugin_extension.py tests/unit/test_plugin_contract_docs.py -v

### 用户故事 5 实现

- [ ] T072 [US5] 在 src/cleanup_assistant/plugins/loader.py 中实现扩展发现路径支持
- [ ] T073 [US5] 在 tests/fixtures/plugins/sample_cache_plugin.py 中添加示例安全缓存插件 fixture
- [ ] T074 [US5] 在 docs/plugins.md 中记录插件作者规则
- [ ] T075 [US5] 运行 US5 验证：uv run pytest tests/integration/test_plugin_extension.py tests/unit/test_plugin_contract_docs.py -v

**检查点**：扩展路径可用，且不扩大插件权限。

---

## Phase 8：Polish 与横切事项

**目的**：项目加固、打包、文档和完整验证。

- [ ] T076 [P] 在 README.md 中更新设置、扫描安全模型和打包说明
- [ ] T077 [P] 在 docs/safety.md 中添加面向用户的安全说明和注册表只读策略
- [ ] T078 [P] 在 docs/performance.md 中添加插件作者性能调优说明
- [ ] T079 运行完整静态检查：uv run ruff format --check . 和 uv run ruff check .
- [ ] T080 运行完整类型检查：uv run mypy src
- [ ] T081 运行完整测试套件：uv run pytest -v
- [ ] T082 运行性能套件：uv run pytest tests/performance -v
- [ ] T083 按 specs/001-windows-cleanup-assistant/quickstart.md 执行 quickstart 验证
- [ ] T084 使用 scripts/package.ps1 构建 Windows 分发包
- [ ] T085 使用 git status --short --branch 验证 .venv、构建产物、日志和本地缓存未被跟踪

---

## 依赖与执行顺序

### 阶段依赖

- **Setup（Phase 1）**：无依赖。
- **Foundational（Phase 2）**：依赖 Setup，阻塞所有用户故事。
- **US1 与 US2（P1）**：依赖 Foundational，可独立实现。
- **US3（P2）**：依赖 US2 扫描结果和基础 planner/executor。
- **US4（P2）**：依赖基础日志能力，可在 US2 或 US3 后集成。
- **US5（P3）**：依赖基础插件加载器，并依赖 US2 证明内置插件扫描行为。
- **Polish**：依赖选定用户故事完成。

### 用户故事依赖

- **US1**：Foundational 后不依赖其他故事。
- **US2**：Foundational 后不依赖其他故事。
- **US3**：依赖 US2，因为清理基于扫描发现项。
- **US4**：使用扫描和清理日志；Foundational 后可启动，但在 US2 后更有价值。
- **US5**：依赖 Foundational 的插件契约/加载器和 US2 的扫描集成。

### 并行机会

- T003-T007 可在 T001 后并行。
- T008-T012 可并行。
- T040-T049 可并行，因为每个内置插件相互隔离。
- UI 面板测试与核心服务测试在修改不同文件时可并行。
- US1 和 US2 可在 Foundational 后并行推进。

## 用户故事 2 并行示例

```text
任务："在 src/cleanup_assistant/plugins/builtins/temp_files.py 中实现 Windows 与用户临时文件插件"
任务："在 src/cleanup_assistant/plugins/builtins/browser_cache.py 中实现浏览器缓存插件"
任务："在 src/cleanup_assistant/plugins/registry.py 中实现只读注册表发现插件"
任务："在 tests/ui/test_results_panel.py 中编写结果面板 UI 冒烟测试"
```

## 实施策略

### MVP 优先

1. 完成 Phase 1 和 Phase 2。
2. 完成 US1 和 US2。
3. 验证用户可以配置策略、扫描广泛类别、审查结果、取消扫描，并确认注册表发现项只读。
4. 在启用清理执行前，先暂停并演示只扫描安全工作流。

### 增量交付

1. 加入 US3：确认式文件清理。
2. 加入 US4：历史和诊断。
3. 加入 US5：外部化清理类别扩展。
4. 完成 polish、打包和完整质量门禁。
