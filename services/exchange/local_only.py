"""Limit the local simulator's HTTP and WebSocket surface before body parsing."""

from starlette.datastructures import Headers
from starlette.responses import JSONResponse

ORIGINS = {
    f"http://{host}:{port}"
    for host in ("127.0.0.1", "localhost")
    for port in (3000, 8000)
}
MAX_REQUEST = 256 * 1024


class LocalOnly:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] not in {"http", "websocket"}:
            return await self.app(scope, receive, send)
        headers = Headers(scope=scope)
        origins = headers.getlist("origin")
        if origins and (len(origins) != 1 or origins[0] not in ORIGINS):
            if scope["type"] == "websocket":
                return await send({"type": "websocket.close", "code": 1008})
            return await JSONResponse({"detail": "Local browser origin required"}, 403)(
                scope, receive, send
            )
        # The archive endpoint enforces its own larger streaming limit.
        if scope.get("method") != "POST" or scope["path"] == "/api/replay/import":
            return await self.app(scope, receive, send)
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            block = message.get("body", b"")
            if len(body) + len(block) > MAX_REQUEST:
                return await JSONResponse({"detail": "Request exceeds 256 KiB"}, 413)(
                    scope, receive, send
                )
            body.extend(block)
            if not message.get("more_body"):
                break

        pending = True

        async def replay():
            nonlocal pending
            if pending:
                pending = False
                return {"type": "http.request", "body": bytes(body)}
            return await receive()

        await self.app(scope, replay, send)
