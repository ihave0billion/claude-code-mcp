"""Slide 56 of BRKDCN-2956: the non-blocking version of the weather server.

Switching to ``httpx.AsyncClient`` lets FastMCP run several ``get_weather``
calls concurrently. The deck measures roughly 23 seconds for four cities
versus 44 seconds for the blocking version, even with one timeout thrown in.

Think of it as a chef boiling water for pasta. The async chef chops
vegetables while the water boils; the blocking chef just waits.

Run with::

    uv run python examples/03_weather_async.py
"""

import httpx
from fastmcp import FastMCP

mcp = FastMCP("Non-blocking REST demo")


@mcp.tool()
async def get_weather(city: str) -> str:
    """Get the current weather forecast for a specific city."""
    url = f"https://wttr.in/{city}?format=3"
    async with httpx.AsyncClient() as client:
        response = await client.get(url)
        return response.text.strip()


if __name__ == "__main__":
    mcp.run()
