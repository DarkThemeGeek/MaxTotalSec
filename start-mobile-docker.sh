#!/usr/bin/env bash
# Start the phone app's Expo server in Docker (no Node.js needed on the laptop).
# Usage:  ./start-mobile-docker.sh            (auto-detects the laptop's Wi-Fi IP)
#         ./start-mobile-docker.sh 192.168.1.23
# Then scan the QR code with Expo Go (phone on the same Wi-Fi). Stop: docker compose stop mobile
set -euo pipefail
cd "$(dirname "$0")"

IP="${1:-}"
if [ -z "$IP" ]; then
  # macOS: Wi-Fi is usually en0, sometimes en1. Linux: first address of hostname -I.
  IP="$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || hostname -I 2>/dev/null | awk '{print $1}' || true)"
fi
if [ -z "$IP" ]; then
  echo "Could not find the laptop's Wi-Fi IP. Run: ./start-mobile-docker.sh <laptop IP>"
  exit 1
fi
echo "Laptop IP: $IP  (the phone must be on the same Wi-Fi)"

[ -f .env ] || cp .env.example .env
export MTS_HOST_IP="$IP"
docker compose up -d                              # backend, broker, console, honeypot
docker compose --profile mobile up -d --build mobile

echo
echo "Waiting for Expo (first start can take a minute)..."
for _ in $(seq 1 90); do
  if docker logs mts-mobile 2>&1 | grep -q "exp://"; then break; fi
  sleep 2
done
docker logs mts-mobile 2>&1 | tail -40
echo
echo "In Expo Go: scan the QR code above, or enter this URL manually: exp://$IP:8083"
echo "Live logs: docker compose logs -f mobile     Stop: docker compose stop mobile"
