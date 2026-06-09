# 数据模型：Windows 清理助手

## CleanupStrategy（清理策略）

表示用户控制的扫描与清理策略。

**字段**

- `enabled_categories`：允许扫描的类别标识集合。
- `default_selected_categories`：默认选中的类别标识集合。
- `maximum_default_safety`：允许自动选中的最高安全等级。
- `skip_recent_hours`：默认选中候选项所需的最小文件年龄。
- `preview_only`：为 true 时禁止破坏性清理执行。
- `include_third_party`：是否允许第三方应用缓存插件。
- `include_registry_scan`：是否允许只读注册表插件。
- `excluded_paths`：扫描必须忽略的用户或系统路径。

**验证规则**

- “需审查”和“只读”发现项永不默认选中。
- `preview_only` 禁止执行清理计划。
- 即使启用注册表扫描，注册表发现项仍保持只读。

## CleanupCategory（清理类别）

表示展示给用户的清理范围。

**字段**

- `id`：稳定的机器可读类别标识。
- `label`：用户可见类别名称。
- `description`：用户可见说明。
- `source`：内置或扩展来源。
- `requires_elevation`：扫描或清理是否可能需要管理员权限。
- `default_enabled`：默认扫描是否启用该类别。

## CleanupFinding（清理发现项）

表示一个扫描结果。

**字段**

- `id`：本次扫描中的稳定标识。
- `category_id`：产生该发现项的类别。
- `kind`：文件、目录、回收站项目、注册表键或逻辑分组。
- `display_name`：用户可见名称。
- `location`：路径、注册表键或逻辑位置。
- `estimated_size_bytes`：可选大小估算。
- `safety`：安全、谨慎、需审查或只读。
- `recommendation`：用户可读建议。
- `evidence`：为何发现并如此分类的依据。
- `selected_by_default`：策略推导的默认选择状态。
- `requires_elevation`：清理是否需要管理员权限。
- `last_modified`：用于年龄策略的可选时间戳。

**状态流转**

已扫描 -> 已过滤 -> 用户选中 -> 已计划 -> 已完成、已跳过或失败。只读发现项停留在已扫描或
已过滤，不能进入已计划。

## CleanupPlan（清理计划）

表示已确认的破坏性操作列表。

**字段**

- `id`：唯一计划标识。
- `created_at`：创建时间。
- `strategy_summary`：扫描使用的策略快照。
- `items`：可删除的已批准文件或目录发现项。
- `estimated_total_bytes`：可用大小估算总和。
- `requires_elevation`：是否有项目需要管理员权限。

**验证规则**

- `items` 中不得包含只读发现项。
- 第一版 `items` 中不得包含注册表发现项。
- `preview_only` 为 true 时不能创建计划。

## ExecutionResult（执行结果）

表示单个项目的清理结果。

**字段**

- `finding_id`：尝试处理的发现项。
- `status`：已完成、已跳过、失败或已取消。
- `bytes_freed`：可选实际释放字节数。
- `message`：用户可读结果。
- `error_code`：可选诊断代码。

## RunLog（运行日志）

表示扫描或清理历史。

**字段**

- `run_id`：唯一运行标识。
- `run_type`：扫描或清理。
- `started_at` 与 `finished_at`：时间戳。
- `strategy_summary`：使用的设置。
- `totals`：按状态和安全等级汇总的计数与字节数。
- `events`：追加式结构化事件。

## RuleExtension（规则扩展）

表示清理规则提供者。

**字段**

- `plugin_id`：稳定标识。
- `version`：扩展版本。
- `categories`：贡献的类别。
- `capabilities`：发现能力和所需权限。

**验证规则**

- 扩展不得暴露删除回调。
- 扩展产出的发现项必须包含安全等级和依据。
