# Quickstart: Windows Cleanup Assistant

## Prerequisites

- Windows 10 or Windows 11
- Python 3.12
- uv installed and available on `PATH`
- Git installed

## Environment Setup

```powershell
uv venv .venv --python 3.12
.\\.venv\\Scripts\\Activate.ps1
uv sync
```

## Run Quality Checks

```powershell
.\\scripts\\test.ps1
```

Expected checks:

- formatting and linting pass
- type checks pass
- unit tests pass
- integration tests pass
- performance tests meet cancellation and streaming expectations

## Run the Application

```powershell
uv run python -m cleanup_assistant.app
```

Manual smoke flow:

1. Open Strategy.
2. Confirm registry scan is read-only.
3. Run scan against test fixture data.
4. Confirm results stream before scan completion.
5. Select safe file findings only.
6. Confirm cleanup.
7. Verify selected files are deleted.
8. Verify logs show completed, skipped, and failed counts.

## Package for Windows

```powershell
.\\scripts\\package.ps1
```

Expected output:

- PyInstaller creates a Windows distributable under `dist/`.
- `.venv`, logs, caches, and build outputs remain untracked by Git.

## Git Check

```powershell
git status --short --branch
```

Expected result after committing intended work:

```text
## 001-windows-cleanup-assistant
```
