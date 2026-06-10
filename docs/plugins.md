# 插件作者指南

Windows 清理助手的插件只负责发现、分类和解释候选清理对象。插件不得删除文件、
清空回收站、修改注册表、移动数据或调用任何破坏性操作。所有清理都必须经过核心
的扫描、用户确认、清理计划、执行器和日志流程。

## 插件入口

插件模块必须暴露 `Plugin`、`PLUGIN` 或 `get_plugins()`，并提供以下元数据：

- `plugin_id`：小写稳定标识。
- `display_name`：用户可读名称。
- `version`：插件版本。
- `categories`：一个或多个 `CleanupCategory`。
- `requires_elevation`：扫描是否可能需要提权。

插件必须实现只读扫描方法：

```python
def scan(context: ScanContext) -> Iterable[CleanupFinding]:
    ...
```

`scan(context)` 应该流式产出 `CleanupFinding`，并频繁检查
`context.cancellation_token.is_cancelled()`。插件可以读取
`context.strategy_snapshot`、`context.environ` 和 `context.clock()`，也可以通过
`context.log_diagnostic(...)` 记录非致命诊断。

## 安全规则

- 插件不得删除、清空、移动、覆盖或修改任何发现对象。
- 插件不得定义 `delete`、`cleanup`、`purge`、`remove` 或 `execute` 等破坏性能力。
- 注册表发现项必须使用 `FindingKind.REGISTRY_KEY` 和 `SafetyLevel.READ_ONLY`。
- 用途不明确、路径不可信、权限不明或解析风险高的对象应标为 `REVIEW` 或 `READ_ONLY`。
- `CleanupFinding.category_id` 必须属于插件声明的 `categories`。
- 插件失败必须被隔离，不应阻止其他插件扫描。

## 扩展路径

应用和测试可以通过 `extension_paths` 显式加载目录中的插件：

```python
from pathlib import Path

from cleanup_assistant.plugins.loader import load_plugins

result = load_plugins(
    (),
    extension_paths=(Path("tests/fixtures/plugins").resolve(),),
)
```

扩展路径不会加入全局 Python import path。目录中的 `*.py` 文件会被逐个加载，
`__init__.py` 和以下划线开头的文件会被忽略。无效插件会记录到 `result.failures`，
不会中断其他插件。

## 示例插件

仓库中的 `tests/fixtures/plugins/sample_cache_plugin.py` 展示了一个最小扩展示例：

- 声明 `sample_cache` 类别。
- 读取 `SAMPLE_CACHE_DIR` 环境配置。
- 只枚举文件并产出 `CleanupFinding`。
- 不提供任何删除方法。

新增插件时，至少要添加发现、策略交互、契约校验和 dry-run 安全测试。插件作者应先运行：

```powershell
uv run pytest tests/integration/test_plugin_extension.py tests/unit/test_plugin_contract_docs.py -v
```
