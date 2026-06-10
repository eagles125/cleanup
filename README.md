# Windows 清理助手

Windows 清理助手是一个使用 Python 3.12 与 PySide6 构建的桌面清理工具。项目采用
Spec Kit + Superpowers + Codex 驱动，并用 Git 管理每个阶段的文档、测试和实现。

应用面向 Windows 10/11，核心流程是先扫描、分类、审查，再由用户确认后执行清理。
注册表发现项在第一版中始终只读，不会被删除或修改。

## 当前能力

- 策略配置：类别启用、默认选择、风险阈值、近期文件保护、仅预览、第三方扫描和注册表扫描开关。
- 扫描审查：内置覆盖 Windows 临时文件、用户临时文件、浏览器缓存、应用缓存、日志、崩溃转储、更新残留、安装器缓存、缩略图、回收站和只读注册表发现项。
- 确认清理：只处理用户选中的可清理项，执行前弹出最终确认。
- 日志历史：清理运行会写入 JSON Lines 日志，并在应用内显示完成、跳过、失败、取消和释放空间。
- 扩展插件：支持通过显式 `extension_paths` 加载只读发现插件，插件不能获得删除能力。

## 环境设置

```powershell
uv venv .venv --python 3.12
.\.venv\Scripts\Activate.ps1
uv sync
```

## 运行应用

```powershell
.\scripts\dev.ps1
```

也可以直接运行：

```powershell
uv run python -m cleanup_assistant.app
```

## 质量检查

```powershell
.\scripts\test.ps1
```

脚本会运行格式检查、lint、mypy 和 pytest。常用的单独命令：

```powershell
uv run ruff format --check .
uv run ruff check .
uv run mypy src tests
uv run pytest -v
uv run pytest tests/performance -v
```

## 打包

```powershell
.\scripts\package.ps1
```

输出目录默认为 `dist/`。构建产物、`.venv`、缓存和本地日志都已通过 `.gitignore`
排除。

## 安全文档与插件文档

- [安全模型](docs/safety.md)
- [性能约束](docs/performance.md)
- [插件作者指南](docs/plugins.md)

## Git 工作流

当前功能分支为 `001-windows-cleanup-assistant`。阶段完成后应先运行完整质量门禁，
再提交对应检查点。提交前建议运行：

```powershell
git status --short --branch
```
