#!/usr/bin/env bash
# Start everything (backend, console, honeypot, phone web app) and show a QR code for the phone.
# The phone app is a WEB APP: the phone only needs a browser (no Expo Go, nothing to install).
# Usage:  ./start-mobile-docker.sh                  (auto-detects the laptop's Wi-Fi IP)
#         ./start-mobile-docker.sh 192.168.1.23     (or give the IP yourself)
#         ./start-mobile-docker.sh https://xyz.trycloudflare.com   (or a public link)
set -euo pipefail
cd "$(dirname "$0")"

ARG="${1:-}"
if [[ "$ARG" == http* ]]; then
  URL="$ARG"
else
  IP="$ARG"
  if [ -z "$IP" ]; then
    # macOS: Wi-Fi is usually en0, sometimes en1. Linux: first address of hostname -I.
    IP="$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || hostname -I 2>/dev/null | awk '{print $1}' || true)"
  fi
  if [ -z "$IP" ]; then
    echo "Could not find the laptop's Wi-Fi IP. Run: ./start-mobile-docker.sh <laptop IP>"
    exit 1
  fi
  URL="http://$IP:8090"
fi

[ -f .env ] || cp .env.example .env
docker compose up -d --build

echo
echo "Waiting for the phone app..."
for _ in $(seq 1 60); do
  curl -sf -o /dev/null http://localhost:8090/ && break
  sleep 2
done

# QR code for the phone camera (qrcode-terminal runs in a throwaway Node container).
docker run --rm node:20-slim sh -c "cd /tmp && npm i -s qrcode-terminal >/dev/null 2>&1 && node -e \"require('qrcode-terminal').generate(process.argv[1], {small: true})\" '$URL'" \
  || echo "(could not draw the QR code; type the address below)"
echo
echo "Phone app:  $URL      <- scan the QR code with the phone camera, or type it in the browser"
echo "Console:    http://localhost:3000"
echo
echo "The phone must be able to reach the laptop (same Wi-Fi without client isolation, or a hotspot)."
echo "Campus/guest Wi-Fi often blocks this: then use a phone hotspot or a public link (see docs/DEMO_CHECK.md)."
