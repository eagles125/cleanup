# Research: Windows Cleanup Assistant

## Decision: Use PySide6 / Qt Widgets for the Windows desktop UI

**Rationale**: The application needs dense tables, category navigation,
progress/cancel controls, modal confirmations, and responsive background work.
Qt Widgets is mature for desktop utilities and has strong model/view support.

**Alternatives considered**: CustomTkinter is lighter but weaker for complex
tables and worker-driven state. Tkinter has minimal dependencies but does not
meet the desired modern Windows UI quality.

## Decision: Use uv, `.venv`, and PyInstaller

**Rationale**: uv gives fast, reproducible Python environment management.
A project-local `.venv` keeps development isolated. PyInstaller is mature for
Windows desktop packaging and integrates well with PySide6 applications.

**Alternatives considered**: Poetry with PyInstaller is workable but slower for
dependency workflows. Nuitka may improve runtime characteristics but adds a
heavier compiler toolchain for the first release.

## Decision: Keep core models in stdlib dataclasses

**Rationale**: Cleanup scans may produce many candidates, so low-overhead
objects matter. Dataclasses with slots and explicit types keep object creation
fast, reduce dependencies, and remain easy to test.

**Alternatives considered**: Pydantic provides validation but adds more runtime
overhead on hot paths. Plain dictionaries are flexible but weaker for typing,
contracts, and refactoring.

## Decision: Plugins discover and classify only

**Rationale**: Safety requires a single deletion path. Plugins can contribute
findings with evidence and risk classification, but the core planner and
executor enforce policy, confirmation, deletion, and logging.

**Alternatives considered**: Letting plugins clean their own findings would
simplify individual plugins but makes safety, logging, rollback reasoning, and
testing inconsistent.

## Decision: Store strategy as local JSON and run logs as JSON Lines

**Rationale**: Strategy settings are small and human-inspectable. JSON Lines
logs allow append-only records, partial-run diagnostics, and easy parsing
without a database.

**Alternatives considered**: SQLite is stronger for querying large histories,
but the first release only needs local history and diagnostics. Plain text logs
are readable but harder to validate and summarize.

## Decision: Use Windows-specific APIs through stdlib or ctypes first

**Rationale**: `winreg` covers registry scanning without extra dependencies.
`ctypes` can call shell APIs for Recycle Bin operations where needed. Keeping
Windows integration lean reduces packaging size and dependency risk.

**Alternatives considered**: pywin32 exposes many Windows APIs but is a larger
dependency. It can be introduced later if ctypes wrappers become too fragile.

## Decision: Background work uses Qt workers with streaming result batches

**Rationale**: The UI must stay responsive while scanning and deleting.
Workers stream batches of findings through signals, support cancellation tokens,
and throttle UI updates to avoid event-loop overload.

**Alternatives considered**: Python threads with direct callbacks can work but
mix UI and worker concerns. Asyncio is not a natural fit for filesystem-heavy
desktop work and Qt integration would add complexity.

## Decision: Performance gates use realistic filesystem fixtures

**Rationale**: The main performance risks are directory traversal, metadata
probing, result accumulation, and UI update volume. Tests with large temporary
fixtures and benchmarks make regressions visible.

**Alternatives considered**: Manual profiling alone is useful during tuning but
does not create repeatable gates. Synthetic microbenchmarks alone do not cover
real traversal and cancellation behavior.
