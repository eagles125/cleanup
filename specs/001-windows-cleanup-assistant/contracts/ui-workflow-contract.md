# Contract: UI Workflow

## Primary Screens

- **Strategy**: category toggles, default selection controls, risk threshold,
  recent-file protection, preview-only mode, and third-party/registry switches.
- **Scan Results**: category navigation, table of findings, filters, search,
  risk indicators, details panel, select/clear controls, and scan progress.
- **Cleanup Confirmation**: selected item count, estimated size, safety summary,
  elevation warning, and final confirmation.
- **Run Log**: scan and cleanup history, totals, item-level outcomes, skipped
  and failed reasons, and log file location.

## Required Workflow

1. User reviews strategy.
2. User starts scan.
3. UI shows streaming results and progress.
4. User can cancel scan.
5. User reviews and selects eligible findings.
6. UI blocks cleanup when preview-only mode is active.
7. UI excludes Read-only findings from cleanup selection.
8. User confirms cleanup summary.
9. UI shows cleanup progress and item-level outcome summary.
10. User can inspect run logs.

## Responsiveness Rules

- Filesystem scanning and deletion never run on the UI thread.
- Worker results are delivered in batches.
- UI table updates are throttled during large scans.
- Cancel requests are acknowledged within 2 seconds for large test fixtures.

## User Safety Rules

- Registry findings must be visually marked Read-only.
- Review and Read-only findings must not be selected by default.
- Permission requirements must be visible before confirmation.
- Partial failures must be shown in the final summary.
