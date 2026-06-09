# 快速开始：Windows 清理助手

## 前置条件

- Windows 10 或 Windows 11
- Python 3.12
- 已安装 uv 且可在 `PATH` 中访问
- 已安装 Git

## 环境设置

```powershell
uv venv .venv --python 3.12
.\\.venv\\Scripts\\Activate.ps1
uv sync
```

## 运行质量检查

```powershell
.\\scripts\\test.ps1
```

预期检查：

- 格式化和 lint 通过
- 类型检查通过
- 单元测试通过
- 集成测试通过
- 性能测试满足取消与流式结果期望

## 运行应用

```powershell
uv run python -m cleanup_assistant.app
```

手动冒烟流程：

1. 打开策略界面。
2. 确认注册表扫描为只读。
3. 对测试 fixture 数据运行扫描。
4. 确认完整扫描结束前结果已开始显示。
5. 只选择安全文件发现项。
6. 确认清理。
7. 验证选中文件已删除。
8. 验证日志展示完成、跳过和失败计数。

## Windows 打包

```powershell
.\\scripts\\package.ps1
```

预期输出：

- PyInstaller 在 `dist/` 下创建 Windows 分发包。
- `.venv`、日志、缓存和构建产物保持未被 Git 跟踪。

## Git 检查

```powershell
git status --short --branch
```

提交完预期工作后的结果：

```text
## 001-windows-cleanup-assistant
```
