"""Slide 35 of BRKDCN-2956: the simplest possible FastMCP server.

Run it standalone with::

    uv run python examples/01_simple_server.py

Or inspect it with::

    uv run fastmcp inspect examples/01_simple_server.py
"""

from fastmcp import FastMCP

mcp = FastMCP("Cisco Live MCP Server")


@mcp.tool
def countAttendees(sessionName: str) -> int:
    """Provides a succinct overview of the number of attendees for a given Cisco Live session.

    Args:
        sessionName (str): The name of the Cisco Live session (e.g., 'BRKDCN-1000', 'BRKSEC-2000').

    Returns:
        int: the number of attendees for the specified session.
    """
    return 123


if __name__ == "__main__":
    mcp.run()
