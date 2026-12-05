"""Request body size limit: anything over MAX_BODY_BYTES gets 413 Payload Too Large.

Plain ASGI middleware, added as the OUTERMOST layer, so it runs before CORS, routing and
auth: an attacker can't make us parse (or log in with) a 2 MB JSON body.
- Content-Length over the limit -> 413 at once, the body is never read.
- No Content-Length (chunked upload) -> bytes are counted while the app reads them;
  past the limit the request is stopped with 413.
- WebSockets and requests without a body (GET) are never affected.
"""

import json

MAX_BODY_BYTES = 64 * 1024   # 64 KB: far above any real request (the biggest is an event, ~1 KB)


async def _send_413(send) -> None:
    body = json.dumps({"error": "payload_too_large",
                       "message": f"request body is larger than {MAX_BODY_BYTES // 1024} KB"}).encode()
    await send({"type": "http.response.start", "status": 413,
                "headers": [(b"content-type", b"application/json"),
                            (b"content-length", str(len(body)).encode()),
                            (b"connection", b"close")]})
    await send({"type": "http.response.body", "body": body})


class BodySizeLimitMiddleware:
    def __init__(self, app, max_bytes: int = MAX_BODY_BYTES):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":                       # websockets, lifespan: untouched
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers") or [])
        length = headers.get(b"content-length")
        if length is not None:
            try:
                too_big = int(length) > self.max_bytes
            except ValueError:
                too_big = False                           # malformed: let the server reject it
            if too_big:
                await _send_413(send)
                return

        # Chunked / unknown length: count the bytes while the app reads the body.
        # Past the limit we answer 413 OURSELVES and tell the app the client is gone
        # (FastAPI would turn any error raised while reading into a 400 instead).
        received = 0
        response_started = False
        rejected = False

        async def counting_receive():
            nonlocal received, response_started, rejected
            if rejected:
                return {"type": "http.disconnect"}
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    rejected = True
                    if not response_started:
                        response_started = True
                        await _send_413(send)
                    return {"type": "http.disconnect"}
            return message

        async def tracking_send(message):
            nonlocal response_started
            if rejected:
                return                                    # 413 already sent: drop the app's answer
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, counting_receive, tracking_send)
        except Exception:
            if not rejected:
                raise                                     # a real error: let the server handle it
