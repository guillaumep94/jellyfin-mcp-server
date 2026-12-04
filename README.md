# jellyfin-mcp-server

[![M8ven Score](https://m8ven.ai/badge/mcp/guillaumep94-jellyfin-mcp-server-6tkpn3?v=6140aa40917c6ce4e0a88fdbee96ce06)](https://m8ven.ai/mcp/guillaumep94-jellyfin-mcp-server-6tkpn3?s=readme)

MCP server that exposes your Jellyfin library to AI clients (Unsloth Studio, Qwen Code, ...) through 4 tools:

| Tool | Purpose |
| --- | --- |
| `search_media` | Search by name (optional type filter) |
| `get_item` | Full details of an item (Jellyfin id as parameter) |
| `get_recent` | Most recently added items |
| `get_recommended` | Personalized recommendations (requires playback/rating history) |

## Structure

- `src/jellyfin_mcp_server/server.py` — the server (tools + stdio/HTTP transports)
- `tests/test_mcp.py` — e2e test: starts the server over stdio and calls the 4 tools against Jellyfin
- `mcp.json` — client configuration for Unsloth Studio
- `jellyfin-openapi-stable.json` — OpenAPI spec of the Jellyfin API (development reference)

## Setup

1. Copy the configuration template (`.env` is a hidden file):
   ```bash
   cp .env.dist .env
   ```
2. Fill in `JELLYFIN_URL`, `JELLYFIN_API_KEY`, `JELLYFIN_USER_ID` in `.env`.

If a variable is missing, the server exits at startup with a message listing the missing ones.

## Running

```bash
# stdio (default) — mode used by clients that spawn the server
uv run python src/jellyfin_mcp_server/server.py

# equivalent via the package entry point
uv run jellyfin-mcp-server

# HTTP on 127.0.0.1:8000, endpoint /mcp
# (host/port configurable via JELLYFIN_MCP_HOST / JELLYFIN_MCP_PORT in .env)
uv run python src/jellyfin_mcp_server/server.py streamable-http
```

## Testing

```bash
uv run python tests/test_mcp.py              # searches for "interstellar"
uv run python tests/test_mcp.py "blade runner"
```

Exits with code 1 if a tool fails.
