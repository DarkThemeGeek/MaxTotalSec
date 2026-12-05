<#
.SYNOPSIS
    MaxTotalSec - one-command startup for the Bluetooth-only phone app.

.DESCRIPTION
    Installs mobile dependencies on first run and starts the Expo dev server
    in this window. Scan the QR code with Expo Go (simulation mode, no BLE
    hardware needed). There is no MQTT broker or event consumer anymore.

.EXAMPLE
    .\start-all.ps1

.EXAMPLE
    .\start-all.ps1 -Tunnel
#>

param(
    [switch]$Tunnel,
    [int]$ExpoPort = 8083,
    [switch]$NoInstall
)

$ErrorActionPreference = "Stop"

$Root   = $PSScriptRoot
$Mobile = Join-Path $Root "mobile"

Write-Host "==================================================" -ForegroundColor Cyan
Write-Host " MaxTotalSec - Physical Layer (Bluetooth only)" -ForegroundColor Cyan
Write-Host "==================================================" -ForegroundColor Cyan

if (-not $NoInstall -and -not (Test-Path (Join-Path $Mobile "node_modules"))) {
    Write-Host "[Deps] Installing mobile dependencies (npm install)..." -ForegroundColor Cyan
    Push-Location $Mobile
    try { npm install } finally { Pop-Location }
}

Set-Location $Mobile

if ($Tunnel) {
    Write-Host "[Expo] Starting tunnel mode on port $ExpoPort ..." -ForegroundColor Cyan
    npx expo start --tunnel --port $ExpoPort --clear
} else {
    Write-Host "[Expo] Starting LAN mode on port $ExpoPort ..." -ForegroundColor Cyan
    Write-Host "[Expo] Phone and PC must be on the same Wi-Fi." -ForegroundColor Yellow
    npx expo start --lan --port $ExpoPort --clear
}
