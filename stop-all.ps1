<#
.SYNOPSIS
    MaxTotalSec - stop the Expo dev server started by start-all.ps1.

.DESCRIPTION
    The app is Bluetooth-only, so there is no broker or backend process to stop.
    You can also press Ctrl+C in the start-all.ps1 window.
#>

Write-Host "Stopping MaxTotalSec Expo dev server..." -ForegroundColor Cyan

Get-CimInstance Win32_Process -Filter "Name = 'node.exe'" |
    Where-Object { $_.CommandLine -like "*expo*start*" } |
    ForEach-Object {
        Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
        Write-Host "[Expo] Stopped dev server PID $($_.ProcessId)." -ForegroundColor Green
    }

Write-Host "Done." -ForegroundColor Yellow
