"""Slide 51 of BRKDCN-2956: REST API tool using a blocking HTTP client.

This works fine for a single city, but Claude can ask for several cities in
one turn. Because ``requests.get`` blocks the event loop, those calls execute
sequentially. The deck measures 44 seconds for four cities. See
``03_weather_async.py`` for the non-blocking version (about half the time).

Run with::

    uv run python examples/02_weather_blocking.py

This example depends on ``requests``; install it with ``uv add requests`` if
it isn't already in your environment.
"""

import requests
from fastmcp import FastMCP

mcp = FastMCP("REST API demo")


@mcp.tool()
def get_weather(city: str) -> str:
    """Get the current weather forecast for a specific city."""
    url = f"https://wttr.in/{city}?format=3"
    response = requests.get(url)
    return response.text.strip()


if __name__ == "__main__":
    mcp.run()
