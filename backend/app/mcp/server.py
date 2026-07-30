"""FastMCP server construction and ASGI app for mounting on FastAPI.

Exposes:
- `mcp_server`  : the FastMCP instance (its session_manager must run inside the app lifespan)
- `mcp_app`     : the streamable-HTTP ASGI app to mount at /mcp (auth middleware attached)
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings

from .auth import MCPAuthMiddleware
from .tools import register_tools

# DNS-rebinding protection defaults to trusting only localhost, which returns
# "421 Misdirected Request" when the server is reached through a tunnel/reverse
# proxy (e.g. Cloudflare, or a hosted deployment) under a different Host header.
# We front the endpoint with our own API-key auth, so disable the host check and
# accept forwarded hosts/origins.
_transport_security = TransportSecuritySettings(
    enable_dns_rebinding_protection=False,
    allowed_hosts=["*"],
    allowed_origins=["*"],
)

# stateless_http keeps each request self-contained — no server-side session store to
# manage, which suits a mounted sub-app driven by external AI tools.
# streamable_http_path="/" serves the endpoint at the mount root, so mounting the app
# at /mcp exposes the MCP endpoint at /mcp (not /mcp/mcp).
mcp_server = FastMCP(
    "ai-trainer",
    stateless_http=True,
    streamable_http_path="/",
    transport_security=_transport_security,
)
register_tools(mcp_server)

mcp_app = mcp_server.streamable_http_app()
mcp_app.add_middleware(MCPAuthMiddleware)
