[CmdletBinding()]
param(
    [switch]$OneFile
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$modeFlag = if ($OneFile) { "--onefile" } else { "--onedir" }

$argsList = @(
    "--noconfirm",
    $modeFlag,
    "--console",
    "--name", "cyber-pet",
    "--collect-data", "pyfiglet",
    "--hidden-import", "animations",
    "--hidden-import", "audio",
    "--hidden-import", "minigame",
    "--hidden-import", "monitor_and_save",
    "--hidden-import", "renderer",
    "--hidden-import", "fourth_wall",
    "--hidden-import", "rhythm_game",
    "pet.py"
)

Write-Host "[BUILD] Running PyInstaller ($modeFlag)..."
& pyinstaller @argsList
if ($LASTEXITCODE -ne 0) {
    Write-Error "PyInstaller failed with exit code $LASTEXITCODE"
    exit $LASTEXITCODE
}

if ($OneFile) {
    $exeItem = Get-Item ".\dist\cyber-pet.exe"
    Write-Host "[BUILD] OneFile artifact ready: $($exeItem.FullName) ($($exeItem.Length) bytes)"
} else {
    $exeItem = Get-Item ".\dist\cyber-pet\cyber-pet.exe"
    $dirSum = (Get-ChildItem -Recurse -File ".\dist\cyber-pet" | Measure-Object -Property Length -Sum).Sum
    Write-Host "[BUILD] OneDir artifact ready: $($exeItem.FullName) (exe=$($exeItem.Length) bytes, dir=$dirSum bytes)"
}
