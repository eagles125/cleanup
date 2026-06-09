# 实施计划：Windows 清理助手

**分支**：`001-windows-cleanup-assistant` | **日期**：2026-06-09 | **规格**：[spec.md](./spec.md)

**输入**：来自 `specs/001-windows-cleanup-assistant/spec.md` 的功能规格

## 摘要

构建一个插件化 Windows 桌面清理助手，使用户能够配置清理策略、扫描广泛清理类别、
审查分类发现项、确认已批准的文件清理、执行单项级清理并查看持久日志。技术方案将
发现插件与核心策略/执行引擎分离，注册表发现项保持只读，并使用可取消后台 worker
支撑响应式 PySide6 UI。

## 技术上下文

**语言/版本**：Python 3.12

**主要依赖**：PySide6 用于 Qt Widgets UI；platformdirs 用于 Windows 应用数据路径；
核心行为优先使用标准库 dataclasses、pathlib、json、logging、sqlite3、winreg、tempfile、
shutil、concurrent.futures、queue、ctypes；PyInstaller 用于打包。

**存储**：用户应用数据目录下的本地 JSON 策略文件与 JSON Lines 运行日志。第一版不需要
服务端或外部数据库。

**测试**：pytest、pytest-qt、pytest-benchmark、ruff、mypy。集成测试使用临时目录和
mock 的 Windows 特定边界。

**目标平台**：Windows 10 与 Windows 11 桌面。

**项目类型**：单体 Python 桌面应用。

**性能目标**：扫描发现项边发现边产出；扫描 100,000 个可丢弃测试文件时结果在完整扫描
结束前出现；大扫描取消请求 2 秒内生效；扫描和清理期间 UI 保持响应；避免候选项无限
制累积在内存中。

**约束**：注册表发现项只读；插件不能删除文件或修改系统状态；破坏性操作必须基于已确认
清理计划；UI 线程不得执行文件遍历或删除；`.venv`、构建产物、日志、缓存和本地应用状态
不得误入 Git。

**规模/范围**：第一版覆盖核心 Windows 清理类别、回收站摘要/操作支持、常见浏览器/应用
缓存、第三方缓存规则、日志、崩溃转储、更新残留、安装器缓存、缩略图缓存和只读废弃注册表
发现项。

## 宪章检查

*门禁：Phase 0 研究前必须通过；Phase 1 设计后再次检查。*

- **安全优先清理**：通过。架构要求先扫描、后确认；包含安全等级、注册表只读和单项日志。
- **用户可控策略**：通过。策略包含类别启用、默认选择、风险阈值、近期文件保护、仅预览和第三方扫描控制。
- **插件契约**：通过。插件只发现和分类；执行引擎负责删除和日志。
- **Python/Windows 质量**：通过。计划使用 Python 3.12、uv、`.venv`、PySide6/Qt Widgets、Windows 应用数据路径、后台 worker 和 PyInstaller。
- **性能与可观测性**：通过。要求流式扫描、批处理、取消、UI 限频、JSON Lines 日志和基准测试。
- **Git 工作流**：通过。工作位于功能分支 `001-windows-cleanup-assistant`，并通过 `.gitignore` 忽略生成物。

## 项目结构

### 本功能文档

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

### 源代码结构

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
├── integration/
├── ui/
└── performance/
scripts/
├── dev.ps1
├── test.ps1
└── package.ps1
```

**结构决策**：使用单一 Python 包并保持严格内部边界。core 与 UI 无关，可脱离 Qt 测试。
plugins 依赖契约和核心模型，但不依赖 UI 或 executor。UI 通过 worker 面向的接口依赖核心
服务。脚本集中封装 uv、测试和打包命令。

## Phase 0：研究

研究决策见 [research.md](./research.md)。技术未知项均已解析：UI 工具包、依赖管理、打包、
插件契约、策略存储、日志格式、Windows API、线程模型和性能检查。

## Phase 1：设计与契约

设计产物：

- [data-model.md](./data-model.md)
- [contracts/plugin-contract.md](./contracts/plugin-contract.md)
- [contracts/strategy-contract.md](./contracts/strategy-contract.md)
- [contracts/ui-workflow-contract.md](./contracts/ui-workflow-contract.md)
- [quickstart.md](./quickstart.md)

设计后宪章检查仍通过。设计保持注册表只读，禁止插件删除文件，使用可取消 worker，并要求
性能与安全验证任务。

## 复杂度追踪

| 违反项 | 必要原因 | 被拒绝的更简单替代方案 |
|--------|----------|------------------------|
| 无 | 计划符合宪章。 | 不适用。 |
