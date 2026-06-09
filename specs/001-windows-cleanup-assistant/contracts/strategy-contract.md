# Contract: Cleanup Strategy

## Purpose

The cleanup strategy records user preferences that control scan scope, default
selection, risk tolerance, and destructive-action availability.

## JSON Shape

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

## Validation Rules

- `version` must be a supported strategy version.
- Unknown categories are ignored and reported to the user.
- `maximum_default_safety` cannot cause Review or Read-only findings to be
  selected by default.
- `skip_recent_hours` must be zero or greater.
- `preview_only` disables cleanup plan execution.
- `excluded_paths` must be normalized before use.

## Defaults

- Common low-risk categories enabled.
- Third-party scanning enabled only for known safe cache locations.
- Registry scanning enabled as read-only.
- Recent-file protection defaults to 24 hours.
- Review and Read-only findings are never selected by default.
