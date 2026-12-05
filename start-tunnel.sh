#!/usr/bin/env bash
# BACKUP for the demo: a temporary public https link to the phone web app, for when the
# Wi-Fi blocks phone -> laptop traffic. Works on any phone, on any network (even mobile data).
#
# WARNING: while it runs, anyone with the link can open the phone app, log in with the demo
# passwords and publish fake events. Stop it right after the demo:  docker compose stop tunnel
set -euo pipefail
cd "$(dirname "$0")"

[ -f .env ] || cp .env.example .env
docker compose up -d                              # make sure the app is running
docker compose --profile tunnel up -d tunnel

echo "Waiting for the public link (Cloudflare quick tunnel)..."
URL=""
for _ in $(seq 1 30); do
  URL="$(docker logs mts-tunnel 2>&1 | grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' | tail -1 || true)"
  [ -n "$URL" ] && break
  sleep 2
done
if [ -z "$URL" ]; then
  echo "No link yet. Check: docker compose logs tunnel"
  exit 1
fi

docker run --rm node:20-slim sh -c "cd /tmp && npm i -s qrcode-terminal >/dev/null 2>&1 && node -e \"require('qrcode-terminal').generate(process.argv[1], {small: true})\" '$URL'" || true
echo
echo "Public phone app:  $URL      <- scan with the phone camera"
echo "Stop it after the demo:  docker compose stop tunnel"
