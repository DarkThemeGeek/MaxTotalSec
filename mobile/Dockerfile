# Phone app as a WEB APP: any phone opens it in the browser, nothing to install
# (no Expo Go). Build the static site with Expo, then serve it with nginx, which also
# forwards /api (REST) and /mqtt (event bus over WebSockets) to the other containers.
FROM node:20-slim AS build
WORKDIR /app
ENV EXPO_NO_TELEMETRY=1

# Dependencies first, so Docker can cache this layer when only code changes.
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY . .
RUN npx expo export --platform web --output-dir dist

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
