[CmdletBinding()]
param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]] $PytestArgs = @()
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")

Push-Location $RepoRoot
try {
    Write-Host "检查代码格式..."
    uv run ruff format --check .

    Write-Host "运行 lint..."
    uv run ruff check .

    Write-Host "运行类型检查..."
    uv run mypy

    Write-Host "运行测试..."
    if ($PytestArgs.Count -gt 0) {
        uv run pytest @PytestArgs
    }
    else {
        uv run pytest -v
    }
}
finally {
    Pop-Location
}
