[CmdletBinding()]
param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]] $AppArgs = @()
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")

Push-Location $RepoRoot
try {
    Write-Host "启动 Windows 清理助手开发入口..."
    uv run python -m cleanup_assistant.app @AppArgs
}
finally {
    Pop-Location
}
