"""MaxTotalSec API (docs/API_CONTRACT.md). Run: uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
Interactive docs: http://localhost:8000/docs
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.app import db
from backend.app.limits import BodySizeLimitMiddleware
from backend.app.api.v1 import actions, ai, auth, demo, devices, entities, events, honeypot, incidents, zones
from backend.app.services.realtime import hub

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

ERROR_CODES = {400: "bad_request", 401: "unauthorized", 403: "forbidden", 404: "not_found",
               409: "conflict", 413: "payload_too_large", 422: "validation_error",
               429: "too_many_requests"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.open_pool()
    hub.start()
    yield
    hub.stop()
    db.close_pool()


app = FastAPI(title="MaxTotalSec API", version="1.0", lifespan=lifespan)

# Console (Vite on :5173) and the phone app call us from other origins. Demo: allow all.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
# Added LAST = runs FIRST (outermost): oversized bodies get 413 before CORS, routing or auth.
app.add_middleware(BodySizeLimitMiddleware)


# Contract error format: { "error": "code", "message": "human readable" }
@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    # Keep the exception's headers (e.g. Retry-After on 429, WWW-Authenticate on 401).
    return JSONResponse({"error": ERROR_CODES.get(exc.status_code, "error"), "message": str(exc.detail)},
                        status_code=exc.status_code, headers=getattr(exc, "headers", None))


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    first = exc.errors()[0] if exc.errors() else {}
    where = ".".join(str(p) for p in first.get("loc", []))
    return JSONResponse({"error": "validation_error", "message": f"{where}: {first.get('msg', 'invalid')}"},
                        status_code=422)


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}


for router in (auth.router, events.router, entities.router, zones.router, incidents.router,
               actions.router, devices.router, ai.router, honeypot.router, demo.router):
    app.include_router(router, prefix="/api/v1")
