"""FastMCP server exposing RESTCONF tools for CSR1000V routers in a CML lab.

Mirrors the structure of the BRKDCN-2956 deck's APIC MCP server:

* An ``auth_manager`` builds authenticated httpx.AsyncClient objects.
* A FastMCP instance decorates a small set of async tools.
* Runs over STDIO by default (Claude Desktop launches the process), or over
  HTTP when started with ``--transport http`` (demo mode: you start and stop
  the server yourself; Claude Desktop reaches it as a Connectors URL).

Tool descriptions matter. Claude does **not** inspect this source; it only
sees the docstrings and type hints, so they are written for an LLM audience.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
from typing import Any

import httpx
from fastmcp import FastMCP

from cisco_csr_mcp.auth_manager import CsrClientPool
from cisco_csr_mcp.inventory import Inventory, load_inventory

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("cisco-csr-mcp")

mcp = FastMCP("Cisco CSR MCP")

_inventory: Inventory = load_inventory()
_pool = CsrClientPool()


async def _client_for(router_name: str) -> tuple[httpx.AsyncClient, str]:
    """Resolve a router name to a ready httpx client + its host."""
    router = _inventory.get(router_name)
    client = await _pool.for_host(router.host).get_client()
    return client, router.host


def _format_http_error(host: str, exc: httpx.HTTPStatusError) -> str:
    return (
        f"Error: {host} returned HTTP {exc.response.status_code}. "
        f"Response: {exc.response.text}"
    )


# --------------------------------------------------------------------------- #
# Inventory                                                                   #
# --------------------------------------------------------------------------- #


@mcp.tool()
def list_routers() -> str:
    """List every CSR1000V router available in this MCP server's inventory.

    Returns a JSON array. Each entry has the fields:

    * ``name`` - the identifier you pass to every other tool in this server.
    * ``host`` - the IP or DNS name the MCP server uses to reach the router.
    * ``description`` - free-form note from the inventory file.

    Call this first if you don't already know which routers exist.
    """
    return json.dumps(_inventory.as_list(), indent=2)


# --------------------------------------------------------------------------- #
# Read tools                                                                  #
# --------------------------------------------------------------------------- #


async def _get_restconf_impl(router: str, path: str) -> str:
    """RESTCONF GET helper. Call this from other tools instead of
    ``get_restconf`` — ``@mcp.tool()`` wraps the public name in a FunctionTool
    that is not directly callable.
    """
    logger.info("GET %s on %s", path, router)
    try:
        client, host = await _client_for(router)
        response = await client.get(f"/data/{path.lstrip('/')}")
        response.raise_for_status()
        return json.dumps(response.json(), indent=2)
    except httpx.HTTPStatusError as e:
        return _format_http_error(host, e)
    except KeyError as e:
        return f"Inventory error: {e}"
    except Exception as e:  # noqa: BLE001
        return f"Unexpected error talking to {router}: {e}"


@mcp.tool()
async def get_restconf(router: str, path: str) -> str:
    """GET arbitrary RESTCONF data from a CSR1000V router.

    Use this to read operational state or running configuration encoded as
    YANG data. The router must have RESTCONF enabled.

    Args:
        router: Name of the router from ``list_routers``
            (e.g. ``"csr1"``).
        path: RESTCONF data path **after** ``/restconf/data/``. Examples:

            * ``"Cisco-IOS-XE-native:native"`` - the full IOS-XE native config
            * ``"Cisco-IOS-XE-native:native/hostname"`` - just the hostname
            * ``"ietf-interfaces:interfaces"`` - interface configuration
            * ``"ietf-interfaces:interfaces-state"`` - interface operational state
            * ``"Cisco-IOS-XE-routing-oper:routing-state"`` - routing state

    Returns:
        Pretty-printed JSON returned by the router, or an error string.
    """
    return await _get_restconf_impl(router, path)


@mcp.tool()
async def get_running_config(router: str) -> str:
    """Return the full IOS-XE native running configuration as YANG-encoded JSON.

    Shortcut for GET on ``Cisco-IOS-XE-native:native``. Use this when the user
    asks for "the config", "show run", or wants to inspect the whole device.

    Args:
        router: Name of the router from ``list_routers``.
    """
    return await _get_restconf_impl(router, "Cisco-IOS-XE-native:native")


@mcp.tool()
async def list_interfaces(router: str) -> str:
    """List all interfaces on a router with their configured IP addresses.

    Reads ``ietf-interfaces:interfaces`` and ``ietf-interfaces:interfaces-state``
    so the result includes both intent (configured) and reality (operational).

    Args:
        router: Name of the router from ``list_routers``.
    """
    logger.info("Listing interfaces on %s", router)
    try:
        client, host = await _client_for(router)
        cfg = await client.get("/data/ietf-interfaces:interfaces")
        oper = await client.get("/data/ietf-interfaces:interfaces-state")
        cfg.raise_for_status()
        oper.raise_for_status()
        return json.dumps(
            {"configuration": cfg.json(), "operational": oper.json()},
            indent=2,
        )
    except httpx.HTTPStatusError as e:
        return _format_http_error(host, e)
    except Exception as e:  # noqa: BLE001
        return f"Unexpected error listing interfaces on {router}: {e}"


@mcp.tool()
async def find_interface_by_ip(router: str, ip: str) -> str:
    """Find the interface on a router that owns a given IPv4 address.

    Loops through configured interfaces and returns the first one whose
    ``ietf-ip:ipv4`` address list contains ``ip``. Returns a helpful message
    if no interface matches.

    Args:
        router: Name of the router from ``list_routers``.
        ip: IPv4 address to search for, e.g. ``"10.0.0.1"``.
    """
    logger.info("Searching for IP %s on %s", ip, router)
    try:
        client, host = await _client_for(router)
        response = await client.get("/data/ietf-interfaces:interfaces")
        response.raise_for_status()
    except httpx.HTTPStatusError as e:
        return _format_http_error(host, e)
    except Exception as e:  # noqa: BLE001
        return f"Unexpected error talking to {router}: {e}"

    payload = response.json()
    interfaces = (
        payload.get("ietf-interfaces:interfaces", {}).get("interface", [])
    )
    for iface in interfaces:
        for addr in iface.get("ietf-ip:ipv4", {}).get("address", []):
            if addr.get("ip") == ip:
                return json.dumps(
                    {"router": router, "interface": iface}, indent=2
                )

    return f"No interface on {router} owns IP {ip}."


# --------------------------------------------------------------------------- #
# Write tools                                                                 #
# --------------------------------------------------------------------------- #


async def _write(
    method: str,
    router: str,
    path: str,
    payload: dict[str, Any] | None,
) -> str:
    try:
        client, host = await _client_for(router)
        url = f"/data/{path.lstrip('/')}"
        if method == "DELETE":
            response = await client.delete(url)
        else:
            response = await client.request(method, url, json=payload)
        response.raise_for_status()
    except httpx.HTTPStatusError as e:
        return _format_http_error(host, e)
    except KeyError as e:
        return f"Inventory error: {e}"
    except Exception as e:  # noqa: BLE001
        return f"Unexpected error talking to {router}: {e}"

    body = response.text.strip() or "(empty body)"
    return (
        f"OK: {method} {path} on {router} returned HTTP "
        f"{response.status_code}. Body: {body}"
    )


@mcp.tool()
async def patch_restconf(
    router: str, path: str, payload: dict[str, Any]
) -> str:
    """Apply a partial (merge) configuration change via RESTCONF PATCH.

    PATCH is the safest write verb: existing fields not in the payload are
    left untouched. Prefer this for most config changes.

    Args:
        router: Name of the router from ``list_routers``.
        path: RESTCONF data path after ``/restconf/data/``. Examples:

            * ``"Cisco-IOS-XE-native:native/hostname"``
            * ``"Cisco-IOS-XE-native:native/interface/GigabitEthernet=1"``
        payload: YANG-encoded JSON object to merge in. The top-level key
            must match the leaf or container named in ``path``. Example for
            setting the hostname::

                {"Cisco-IOS-XE-native:hostname": "csr1-renamed"}

    Returns:
        Status string describing what the router did.
    """
    logger.info("PATCH %s on %s", path, router)
    return await _write("PATCH", router, path, payload)


@mcp.tool()
async def put_restconf(
    router: str, path: str, payload: dict[str, Any]
) -> str:
    """Replace a RESTCONF resource via PUT.

    PUT is destructive at the targeted path: anything not in ``payload`` is
    removed from that subtree. Reach for ``patch_restconf`` first unless the
    user specifically wants a full replace.

    Args:
        router: Name of the router from ``list_routers``.
        path: RESTCONF data path after ``/restconf/data/``.
        payload: YANG-encoded JSON object representing the new state of
            ``path``.
    """
    logger.info("PUT %s on %s", path, router)
    return await _write("PUT", router, path, payload)


@mcp.tool()
async def delete_restconf(router: str, path: str) -> str:
    """Delete the RESTCONF resource at ``path`` from a router.

    Used for removing a configured object (an interface stanza, a static route,
    etc.). Confirm with the user before calling this; it removes config.

    Args:
        router: Name of the router from ``list_routers``.
        path: RESTCONF data path after ``/restconf/data/``.
    """
    logger.info("DELETE %s on %s", path, router)
    return await _write("DELETE", router, path, None)


# --------------------------------------------------------------------------- #
# Entry point                                                                 #
# --------------------------------------------------------------------------- #


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="cisco-csr-mcp",
        description=(
            "Cisco CSR MCP server. STDIO by default; pass --transport http for "
            "the demo workflow where you start and stop the server manually "
            "and Claude Desktop reaches it via Connectors."
        ),
    )
    parser.add_argument(
        "--transport",
        choices=["stdio", "http"],
        default=os.getenv("MCP_TRANSPORT", "stdio"),
        help="stdio (default, Claude Desktop subprocess) or http (long-lived).",
    )
    parser.add_argument(
        "--host",
        default=os.getenv("MCP_HOST", "127.0.0.1"),
        help="HTTP bind address (default 127.0.0.1, loopback only).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.getenv("MCP_PORT", "8765")),
        help="HTTP port (default 8765).",
    )
    parser.add_argument(
        "--path",
        default=os.getenv("MCP_PATH", "/mcp"),
        help="HTTP endpoint path (default /mcp).",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    router_list = ", ".join(_inventory.names())

    if args.transport == "http":
        url = f"http://{args.host}:{args.port}{args.path}"
        logger.info(
            "Starting Cisco CSR MCP server (HTTP) with %d router(s): %s",
            len(_inventory),
            router_list,
        )
        logger.info("MCP endpoint: %s", url)
        logger.info(
            "Add this URL as a custom connector in Claude Desktop "
            "(Settings > Connectors > Add Custom Connector)."
        )
        mcp.run(
            transport="http",
            host=args.host,
            port=args.port,
            path=args.path,
            stateless_http=True,
            show_banner=False,
        )
    else:
        logger.info(
            "Starting Cisco CSR MCP server (STDIO) with %d router(s): %s",
            len(_inventory),
            router_list,
        )
        mcp.run(transport="stdio", show_banner=False)


if __name__ == "__main__":
    main()
