# 契约：清理策略

## 目的

清理策略记录用户偏好，用于控制扫描范围、默认选择、风险容忍度和破坏性操作可用性。

## JSON 结构

```json
{
  "version": 1,
  "enabled_categories": ["windows_temp", "user_temp"],
  "default_selected_categories": ["windows_temp", "user_temp"],
  "maximum_default_safety": "caution",
  "skip_recent_hours": 24,
  "preview_only": false,
  "include_third_party": true,
  "include_registry_scan": true,
  "excluded_paths": []
}
```

## 验证规则

- `version` 必须是受支持的策略版本。
- 未知类别会被忽略并报告给用户。
- `maximum_default_safety` 不能导致“需审查”或“只读”发现项默认选中。
- `skip_recent_hours` 必须大于或等于 0。
- `preview_only` 禁用清理计划执行。
- `excluded_paths` 使用前必须规范化。

## 默认值

- 默认启用常见低风险类别。
- 仅对已知安全缓存位置启用第三方扫描。
- 注册表扫描默认只读。
- 近期文件保护默认为 24 小时。
- “需审查”和“只读”发现项永不默认选中。
