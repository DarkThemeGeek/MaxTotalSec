<#
.SYNOPSIS
    MaxTotalSec - stop the demo stack started by start-all.ps1.
#>

Write-Host "Stopping MaxTotalSec demo stack..." -ForegroundColor Cyan

# Stop the Mosquitto container
docker rm -f max-total-sec-mqtt 2>$null | Out-Null
Write-Host "[Broker] Container stopped (if it was running)." -ForegroundColor Green

# Stop the physical event consumer (match by command line)
Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" |
    Where-Object { $_.CommandLine -like "*physical_event_consumer.py*" } |
    ForEach-Object {
        Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
        Write-Host "[Backend] Stopped consumer PID $($_.ProcessId)." -ForegroundColor Green
    }

Write-Host "Done. Close the Expo window manually (or press Ctrl+C in it)." -ForegroundColor Yellow
