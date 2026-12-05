# MaxTotalSec console

React + TypeScript + Vite dashboard for the control room.

- With Docker (normal way): `docker compose up -d --build` in the repo root, then open http://localhost:3000
- Development with hot reload: start the backend with Docker, then here:
  `npm install` and `npm run dev` -> http://localhost:5173 (API calls are proxied to :8000)

Login with the demo accounts shown on the login screen. Responder and admin can run the demo scenarios
from the top bar; admin can reset the demo.
