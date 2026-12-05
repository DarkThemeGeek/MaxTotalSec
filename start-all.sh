#!/usr/bin/env bash
#
# MaxTotalSec - start the physical-layer phone app (Linux / macOS).
#
# The app is Bluetooth-only: login + proximity verification over BLE.
# No MQTT broker and no event consumer are needed (there are no events).
# Expo runs in this terminal; scan the QR code with Expo Go.

set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
MOBILE="$ROOT/mobile"

TUNNEL=0
NO_INSTALL=0
EXPO_PORT=8083

usage() {
    cat <<'EOF'
Usage: ./start-all.sh [options]

  -t, --tunnel            Start Expo in tunnel mode (phone on another network)
  -p, --expo-port PORT    Expo port (default: 8083)
      --no-install        Skip automatic npm install
  -h, --help              Show this help

Examples:
  ./start-all.sh
  ./start-all.sh --tunnel --expo-port 8084

Real BLE authentication needs a development build (see mobile/README.md).
Expo Go runs the app in simulation mode, which needs no Bluetooth hardware.
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        -t|--tunnel) TUNNEL=1; shift ;;
        -p|--expo-port)
            [[ $# -ge 2 ]] || { echo "Missing value for $1" >&2; exit 1; }
            EXPO_PORT="$2"; shift 2 ;;
        --expo-port=*) EXPO_PORT="${1#*=}"; shift ;;
        --no-install) NO_INSTALL=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Unknown option: $1" >&2; usage >&2; exit 1 ;;
    esac
done

if [[ ! "$EXPO_PORT" =~ ^[0-9]+$ ]]; then
    echo "Expo port must be a number, got: $EXPO_PORT" >&2
    exit 1
fi

if [[ -t 1 && -z ${NO_COLOR+x} ]]; then
    CYAN=$'\033[36m'; YELLOW=$'\033[33m'; RESET=$'\033[0m'
else
    CYAN=''; YELLOW=''; RESET=''
fi
info() { printf '%s%s%s\n' "$CYAN" "$*" "$RESET"; }
warn() { printf '%s%s%s\n' "$YELLOW" "$*" "$RESET"; }

info "=================================================="
info " MaxTotalSec - Physical Layer (Bluetooth only)"
info "=================================================="

if [[ $NO_INSTALL -eq 0 && ! -d "$MOBILE/node_modules" ]]; then
    info "[Deps] Installing mobile dependencies (npm install)..."
    (cd "$MOBILE" && npm install)
fi

cd "$MOBILE"

if [[ $TUNNEL -eq 1 ]]; then
    info "[Expo] Starting tunnel mode on port $EXPO_PORT ..."
    exec npx expo start --tunnel --port "$EXPO_PORT" --clear
else
    info "[Expo] Starting LAN mode on port $EXPO_PORT ..."
    warn "[Expo] Phone and computer must be on the same Wi-Fi."
    exec npx expo start --lan --port "$EXPO_PORT" --clear
fi
