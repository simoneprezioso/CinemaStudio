param([ValidateRange(0, 2)][int]$Panel = 0)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
if ($Panel -eq 0) {
    $python = Join-Path $projectRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $python)) {
        $python = (Get-Command python).Source
    }
    & $python (Join-Path $PSScriptRoot 'live_trial.py')
    exit $LASTEXITCODE
}

$Host.UI.RawUI.WindowTitle = "Cinema Studio | Session $Panel"
Add-Type -AssemblyName System.Windows.Forms
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class CinemaConsole {
    [DllImport("kernel32.dll")] public static extern IntPtr GetConsoleWindow();
    [DllImport("user32.dll")] public static extern bool MoveWindow(
        IntPtr handle, int x, int y, int width, int height, bool repaint);
}
'@
$area = [System.Windows.Forms.Screen]::PrimaryScreen.WorkingArea
$width = [int]($area.Width / 2)
$left = $area.Left + ($Panel - 1) * $width
[void][CinemaConsole]::MoveWindow([CinemaConsole]::GetConsoleWindow(), $left, $area.Top, $width, $area.Height, $true)
Write-Host "CINEMA STUDIO   /   SESSION $Panel" -ForegroundColor Green
Write-Host 'Room 99   |   2026-11-25   |   21:00   |   1 ticket' -ForegroundColor Cyan
& $env:CINEMA_PYTHON -u (Join-Path $projectRoot 'core\src\main.py')
if ($LASTEXITCODE -ne 0) {
    Read-Host 'Press Enter to close'
}
