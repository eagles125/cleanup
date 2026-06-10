[CmdletBinding()]
param(
    [string] $Name = "CleanupAssistant",
    [string] $OutputDir = "dist",
    [switch] $Clean
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")

Push-Location $RepoRoot
try {
    $IconPath = "src\cleanup_assistant\resources\app.ico"

    $PyInstallerArgs = @(
        "--noconfirm",
        "--name", $Name,
        "--windowed",
        "--paths", "src",
        "--distpath", $OutputDir,
        "--workpath", "build",
        "--specpath", "build",
        "--collect-all", "PySide6",
        "--collect-submodules", "cleanup_assistant.plugins",
        "src\cleanup_assistant\app.py"
    )

    if ((Test-Path $IconPath) -and ((Get-Item $IconPath).Length -gt 0)) {
        $PyInstallerArgs = @("--icon", $IconPath) + $PyInstallerArgs
    }
    else {
        Write-Warning "未找到有效应用图标，打包时将使用 PyInstaller 默认图标。"
    }

    if ($Clean) {
        $PyInstallerArgs = @("--clean") + $PyInstallerArgs
    }

    Write-Host "运行 PyInstaller 打包入口..."
    uv run pyinstaller @PyInstallerArgs
}
finally {
    Pop-Location
}
