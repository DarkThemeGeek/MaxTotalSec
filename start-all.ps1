<#
.SYNOPSIS
    MaxTotalSec - one-command startup for the full demo stack.

.DESCRIPTION
    Starts:
      1. Mosquitto MQTT broker (Docker) on ports 1883 + 9001
      2. Backend physical event consumer (new PowerShell window)
      3. Expo dev server (this window) - phone scans the QR code

    By default uses --lan so the phone auto-detects the broker IP from Expo's
    host URI (phone and PC must be on the same Wi-Fi). Use -Tunnel with a
    -BrokerUrl if the phone is on a different network.

.EXAMPLE
    .\start-all.ps1

.EXAMPLE
    .\start-all.ps1 -Tunnel -BrokerUrl "wss://your-public-broker:8084/mqtt"
#>

param(
    [switch]$Tunnel,
    [string]$BrokerUrl = "",
    [switch]$NoBroker,
    [int]$ExpoPort = 8083
)

$ErrorActionPreference = "Stop"

$Root    = $PSScriptRoot
$Mobile  = Join-Path $Root "mobile"
$Backend = Join-Path $Root "backend"
$Conf    = Join-Path $Mobile "mosquitto.conf"

function Test-PortOpen([int]$Port) {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $client.Connect("127.0.0.1", $Port)
        return $true
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

Write-Host "==================================================" -ForegroundColor Cyan
Write-Host " MaxTotalSec - Full Demo Stack" -ForegroundColor Cyan
Write-Host "==================================================" -ForegroundColor Cyan

# ---------------------------------------------------------------------------
# 1. MQTT broker
# ---------------------------------------------------------------------------
if ($NoBroker) {
    Write-Host "[Broker] Skipped (-NoBroker)." -ForegroundColor Yellow
} elseif (Test-PortOpen 1883) {
    Write-Host "[Broker] Already listening on 1883 - skipping." -ForegroundColor Yellow
} else {
    Write-Host "[Broker] Starting Mosquitto via Docker..."
    docker rm -f max-total-sec-mqtt 2>$null | Out-Null
    docker run -d --name max-total-sec-mqtt `
        -p 1883:1883 -p 9001:9001 `
        -v "${Conf}:/mosquitto/config/mosquitto.conf" `
        eclipse-mosquitto:2

    if ($LASTEXITCODE -ne 0) {
        Write-Error "[Broker] Docker failed. Start Mosquitto manually or install Docker."
    }
    Start-Sleep -Seconds 2

    if (Test-PortOpen 1883) {
        Write-Host "[Broker] Ready on 1883 (MQTT) and 9001 (WebSocket)." -ForegroundColor Green
    } else {
        Write-Warning "[Broker] Port 1883 not reachable - check Docker."
    }
}

# ---------------------------------------------------------------------------
# 2. Backend physical event consumer (separate window so output stays visible)
# ---------------------------------------------------------------------------
Write-Host "[Backend] Starting physical event consumer in a new window..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "cd '$Backend'; python physical_event_consumer.py --host 127.0.0.1 --port 1883"
)
Write-Host "[Backend] Events will print live. Stored in backend\events.db and physical_events.jsonl" -ForegroundColor Green

# ---------------------------------------------------------------------------
# 3. Expo dev server (this window - QR code appears here)
# ---------------------------------------------------------------------------
Set-Location $Mobile

if ($Tunnel) {
    if ($BrokerUrl) {
        $env:EXPO_PUBLIC_MQTT_BROKER = $BrokerUrl
        Write-Host "[Expo] Broker URL set to: $BrokerUrl" -ForegroundColor Green
    } else {
        Write-Warning "[Expo] Tunnel mode without -BrokerUrl: the app will load, but MQTT cannot reach your local broker. Pass -BrokerUrl with a publicly reachable ws/wss URL."
    }
    Write-Host "[Expo] Starting tunnel mode on port $ExpoPort ..." -ForegroundColor Cyan
    npx expo start --tunnel --port $ExpoPort --clear
} else {
    Write-Host "[Expo] Starting LAN mode on port $ExpoPort (broker IP auto-detected)..." -ForegroundColor Cyan
    Write-Host "[Expo] Phone and PC must be on the same Wi-Fi." -ForegroundColor Yellow
    npx expo start --lan --port $ExpoPort --clear
}
