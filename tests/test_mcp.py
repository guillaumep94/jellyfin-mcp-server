"""Test the jellyfin_mcp server in stdio mode.

A stdio MCP client does exactly what Unsloth Studio does:
it spawns the server as a subprocess and exchanges JSON-RPC
over stdin/stdout. This script plays that role to verify that
the server starts, exposes its tools, and that the 4 calls
reach Jellyfin and get a response.

Usage:
    uv run python tests/test_mcp.py              # searches for "interstellar"
    uv run python tests/test_mcp.py "blade runner"

Exits with code 1 if a tool fails.
"""

import asyncio
import json
import sys
from pathlib import Path

from dotenv import dotenv_values
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

# Project root: the parent folder of tests/
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def check_api_key() -> None:
    """Preflight: is the API key set in .env?

    The client does not load .env itself (the server does),
    so we read the file directly to detect an empty key before
    spawning the server and calling a tool.
    """
    values = dotenv_values(PROJECT_ROOT / ".env")
    key = (values.get("JELLYFIN_API_KEY") or "").strip()
    if not key:
        print("ERROR: JELLYFIN_API_KEY is empty in .env — paste your key and run again.")
        sys.exit(1)
    print(f"API key present in .env ({len(key)} characters).")


def show_item(item: dict) -> None:
    """Print a readable summary of a full item (the Jellyfin DTO is very verbose)."""
    print(f"  - {item.get('Name')} ({item.get('ProductionYear')}) [{item.get('Type')}]")
    overview = item.get("Overview")
    if overview:
        print(f"    Synopsis : {overview[:120]}{'…' if len(overview) > 120 else ''}")
    if item.get("Genres"):
        print(f"    Genres   : {', '.join(item['Genres'])}")
    ticks = item.get("RuntimeTicks")
    if ticks:
        # 1 min = 60 s x 10,000,000 ticks/s = 600,000,000 ticks
        print(f"    Runtime  : {ticks // 600_000_000} min")
    if item.get("Path"):
        print(f"    File     : {item['Path']}")


async def call_tool(session, name: str, args: dict) -> list:
    """Call an MCP tool and return the results parsed as JSON.

    In v2, a list returned by the tool becomes one content block
    per element; a lone dict becomes a single block. In both cases,
    parsing each block yields a list of items. Returns [] if the
    tool returned an error (printed here).
    """
    label = ", ".join(f"{k}={v!r}" for k, v in args.items())
    print(f"\n=== {name}({label}) ===")
    result = await session.call_tool(name, args)
    if result.is_error:
        print("  ERROR returned by the tool:")
        for block in result.content:
            print(f"  {block.text}")
        return []
    return [json.loads(block.text) for block in result.content]


async def main(query: str) -> None:
    check_api_key()

    # Spawn the server with `uv run` from the project root.
    # cwd is required: uv must find pyproject.toml to use the right venv.
    server = StdioServerParameters(
        command="uv",
        args=["run", "python", "src/jellyfin_mcp_server/server.py"],
        cwd=PROJECT_ROOT,
    )

    # Failures are collected and reported AFTER the session is closed:
    # a sys.exit() inside the anyio block would produce an unreadable
    # ExceptionGroup instead of a clean one-liner.
    failures: list[str] = []

    # stdio_client starts the subprocess and yields the two pipes
    # (read = server stdout, write = server stdin)
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            # MCP handshake: both sides exchange their capabilities
            await session.initialize()

            tools = await session.list_tools()
            print("Tools exposed by the server:")
            for t in tools.tools:
                print(f"  - {t.name} : {(t.description or '').strip()}")

            # 1/4 — search_media: compact results, printed as-is
            found = await call_tool(session, "search_media", {"query": query})
            for item in found:
                print(json.dumps(item, ensure_ascii=False, indent=2))
            if not found:
                failures.append("search_media")

            # 2/4 — get_item with the first id found (full DTO -> summary)
            if found:
                item = await call_tool(session, "get_item", {"item_id": found[0]["id"]})
                if not item:
                    failures.append("get_item")
                else:
                    show_item(item[0])

            # 3/4 — get_recent: one line per item (max 5 for readability)
            recent = await call_tool(session, "get_recent", {})
            if not recent:
                failures.append("get_recent (empty result)")
            else:
                for i in recent[:5]:
                    print(f"  - {i.get('Name')} ({i.get('ProductionYear')}) [{i.get('Type')}]")
                if len(recent) > 5:
                    print(f"  … and {len(recent) - 5} more")

            # 4/4 — get_recommended: recommendation categories.
            # An empty result is NORMAL for now: the engine needs a
            # playback/rating history to make recommendations.
            recs = await call_tool(session, "get_recommended", {})
            if not recs:
                print("  (no recommendations yet — normal without playback history)")
            else:
                for cat in recs:
                    print(f"  - {cat.get('Name')}: {len(cat.get('Items', []))} movies")

    # Final report, once the session is closed cleanly
    print()
    if failures:
        print(f"FAILURE: {', '.join(failures)}")
        sys.exit(1)
    print("✔ All 4 tools responded correctly.")


if __name__ == "__main__":
    query = sys.argv[1] if len(sys.argv) > 1 else "interstellar"
    asyncio.run(main(query))
