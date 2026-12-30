"""MCP server exposing self-hosted SearXNG search, with optional token auth.

If MCP_TOKEN env var is set, every HTTP request to the endpoint must carry
the token either as  Authorization: Bearer <token>  header or as a
?token=<token>  query parameter. Otherwise 401 is returned.
"""
import os

import httpx
import uvicorn
from fastmcp import FastMCP
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

SEARXNG_URL = os.environ.get("SEARXNG_URL", "http://searxng:8080")
MCP_TOKEN = os.environ.get("MCP_TOKEN", "")

mcp = FastMCP("searxng")


@mcp.tool()
async def websearch(
    query: str,
    categories: str = "",
    language: str = "",
    max_results: int = 10,
) -> str:
    """Search the web via self-hosted SearXNG (meta-search, no API key)."""
    params = {
        "q": query,
        "format": "json",
        "categories": categories,
        "language": language,
    }
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get(f"{SEARXNG_URL}/search", params=params)
        r.raise_for_status()
        data = r.json()

    results = data.get("results", [])[:max_results]
    if not results:
        return "No results."

    lines = []
    for i, item in enumerate(results, 1):
        lines.append(
            f"{i}. {item.get('title', '')}\n"
            f"   {item.get('url', '')}\n"
            f"   {(item.get('content') or '').strip()}"
        )
    return "\n".join(lines)


class TokenAuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        auth = request.headers.get("authorization", "")
        token = request.query_params.get("token", "")
        if auth != f"Bearer {MCP_TOKEN}" and token != MCP_TOKEN:
            return JSONResponse({"error": "unauthorized"}, status_code=401)
        return await call_next(request)


app = mcp.streamable_http_app()
if MCP_TOKEN:
    app.add_middleware(TokenAuthMiddleware)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8001")))