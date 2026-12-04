import os
import requests
from pathlib import Path
from mcp_types import ToolAnnotations

from mcp.server.mcpserver import MCPServer
from dotenv import load_dotenv

# Anchored to the project root (2 levels above this file):
# works no matter which cwd a client (Studio, test, ...) launches the server from.
load_dotenv(Path(__file__).resolve().parents[2] / ".env")

_REQUIRED = ("JELLYFIN_URL", "JELLYFIN_API_KEY", "JELLYFIN_USER_ID")
_missing = [v for v in _REQUIRED if not os.environ.get(v)]
if _missing:
    raise SystemExit(
        f"Incomplete .env — missing variables: {', '.join(_missing)}.\n"
        "Copy .env.dist to .env and fill in the values."
    )

BASE_URL = os.environ["JELLYFIN_URL"]
API_KEY  = os.environ["JELLYFIN_API_KEY"]
USER_ID = os.environ["JELLYFIN_USER_ID"]

HEADERS = {"Authorization": f'MediaBrowser Token="{API_KEY}"'}
mcp = MCPServer("jellyfin")

READ_ONLY = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=True,
)

def _get(path: str, params: dict | None = None):
    r = requests.get(f"{BASE_URL}{path}", headers=HEADERS,
                     params=params or {}, timeout=30)
    r.raise_for_status()
    return r.json()

@mcp.tool(annotations=READ_ONLY)
def search_media(query: str, item_types: str = "", limit: int = 10) -> list:
    """Search the Jellyfin library by name.
    item_types: comma-separated (Movie, Series, ...). Returns id, name, type, year, rating, path."""
    limit = max(1, limit)
    params = {
        "SearchTerm": query,
        "Recursive": "true",
        "Limit": limit,
        "Fields": "Id,Name,Type,ProductionYear,CommunityRating,Path",
        "Format": "DtoJson",
    }
    if item_types:
        params["IncludeItemTypes"] = item_types
    data = _get("/Items", params)
    return [{
        "id": i["Id"],
        "name": i["Name"],
        "type": i["Type"],
        "year": i.get("ProductionYear"),
        "rating": i.get("CommunityRating"),
        "path": i.get("Path")
    }
        for i in data.get("Items", [])]

@mcp.tool(annotations=READ_ONLY)
def get_item(item_id: str) -> dict:
    """Get details for a single item by its Jellyfin Id."""
    return _get(f"/Items/{item_id}", {"userId": USER_ID})

@mcp.tool(annotations=READ_ONLY)
def get_recommended(limit: int = 10) -> list:
    """Get personalized movie recommendations from the library."""
    # /Items/Recommended does not exist in Jellyfin 12.x -> /Movies/Recommendations
    # (returns a direct array of recommendation categories)
    limit = max(1, limit)
    return _get("/Movies/Recommendations", {"userId": USER_ID, "itemLimit": limit})

@mcp.tool(annotations=READ_ONLY)
def get_recent(limit: int = 15) -> list:
    """Get the most recently added items."""
    # /Items/Latest returns a direct array (not an {Items: [...]} object)
    limit = max(1, limit)
    return _get("/Items/Latest", {"Limit": limit, "userId": USER_ID,
                                  "Fields": "Id,Name,Type,ProductionYear,PremiereDate"})

def main() -> None:
    import sys
    transport = sys.argv[1] if len(sys.argv) > 1 else "stdio"

    try:
        if transport == "streamable-http":
            mcp.run(transport="streamable-http",
                    host=os.environ.get("JELLYFIN_MCP_HOST", "127.0.0.1"),
                    port=int(os.environ.get("JELLYFIN_MCP_PORT", "8000")))
        else:
            mcp.run()
    except KeyboardInterrupt:
        print("\nJellyfin MCP server stopped.")

if __name__ == "__main__":
    main()
