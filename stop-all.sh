#!/usr/bin/env bash
#
# MaxTotalSec - stop the Expo dev server started by start-all.sh (Linux / macOS).

set -uo pipefail

EXPO_PORT=8083
usage() {
    cat <<'EOF'
Usage: ./stop-all.sh [options]

  -p, --port PORT    Expo port to stop (default: 8083)
  -a, --all          Stop every Expo dev server on this machine
  -h, --help         Show this help

The app is Bluetooth-only, so there is no broker or backend process to stop.
You can also just press Ctrl+C in the start-all.sh terminal.
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        -p|--port)
            [[ $# -ge 2 ]] || { echo "Missing value for $1" >&2; exit 1; }
            EXPO_PORT="$2"; shift 2 ;;
        --port=*) EXPO_PORT="${1#*=}"; shift ;;
        -a|--all) ALL=1; shift ;;
        -h|--help) usage; exit 0 ;;
        *) echo "Unknown option: $1" >&2; usage >&2; exit 1 ;;
    esac
done

ALL=${ALL:-0}
if [[ -t 1 && -z ${NO_COLOR+x} ]]; then
    CYAN=$'\033[36m'; GREEN=$'\033[32m'; YELLOW=$'\033[33m'; RESET=$'\033[0m'
else
    CYAN=''; GREEN=''; YELLOW=''; RESET=''
fi
info() { printf '%s%s%s\n' "$CYAN" "$*" "$RESET"; }
ok()   { printf '%s%s%s\n' "$GREEN" "$*" "$RESET"; }
warn() { printf '%s%s%s\n' "$YELLOW" "$*" "$RESET"; }

info "Stopping MaxTotalSec Expo dev server..."

if [[ $ALL -eq 1 ]]; then
    pattern='expo.*start'
else
    pattern="expo.*start.*--port[ =]$EXPO_PORT"
fi

if command -v pkill >/dev/null 2>&1 && pkill -f "$pattern"; then
    ok "[Expo] Dev server stopped."
else
    warn "[Expo] No matching dev server found (port $EXPO_PORT). Press Ctrl+C in its terminal."
fi
