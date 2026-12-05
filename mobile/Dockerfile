# Expo dev server for the phone app, so the laptop doesn't need Node.js.
# The phone (Expo Go) loads the app from http://<laptop IP>:8083.
# Start it with ./start-mobile-docker.sh from the repository root.
FROM node:20-slim

WORKDIR /app
ENV EXPO_NO_TELEMETRY=1

# Dependencies first, so Docker can cache this layer when only code changes.
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY . .

EXPOSE 8083
# REACT_NATIVE_PACKAGER_HOSTNAME (the laptop's Wi-Fi IP) must be set: it is the address
# Expo puts in the QR code. Inside Docker, Expo would otherwise use the container's IP.
CMD ["sh", "-c", "if [ -z \"$REACT_NATIVE_PACKAGER_HOSTNAME\" ]; then echo 'Set MTS_HOST_IP to the laptop Wi-Fi IP (use ./start-mobile-docker.sh)'; exit 1; fi; exec npx expo start --lan --port 8083"]
