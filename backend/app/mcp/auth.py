"""API-key authentication for the MCP endpoint.

Guards the mounted /mcp app only — the REST API is unaffected. Accepts the key via
`Authorization: Bearer <key>` or `X-API-Key: <key>`. When no keys are configured the
endpoint is left open (a startup warning is logged elsewhere) so local development and
first-run testing are not blocked.
"""

from __future__ import annotations

import hmac

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from ..config import get_settings
from ..utils.logging import get_logger

logger = get_logger(__name__)


def _extract_key(headers) -> str | None:
    auth = headers.get("authorization")
    if auth and auth.lower().startswith("bearer "):
        return auth[7:].strip()
    api_key = headers.get("x-api-key")
    if api_key:
        return api_key.strip()
    return None


class MCPAuthMiddleware(BaseHTTPMiddleware):
    """Constant-time bearer/API-key check at the ASGI boundary of /mcp."""

    async def dispatch(self, request: Request, call_next):
        allowed = get_settings().mcp_api_key_list
        if not allowed:
            # Unauthenticated mode — permitted but noisy by design.
            return await call_next(request)

        provided = _extract_key(request.headers)
        if not provided or not any(hmac.compare_digest(provided, k) for k in allowed):
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        return await call_next(request)
