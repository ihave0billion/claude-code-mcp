"""Authenticated httpx clients for the CSR1000V RESTCONF endpoint.

Mirrors the pattern used in the BRKDCN-2956 deck's ApicClient, adapted for
RESTCONF on IOS-XE:

* IOS-XE RESTCONF uses HTTP Basic auth on every request (no /login endpoint).
* Each router gets its own cached httpx.AsyncClient so connection pools and
  keep-alives are reused across tool calls.
* Self-signed certs are allowed by default (lab reality).
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass

import httpx
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CsrCredentials:
    """Lab-wide credentials, loaded once from the environment."""

    username: str
    password: str
    port: int
    verify_ssl: bool
    timeout: float

    @classmethod
    def from_env(cls) -> "CsrCredentials":
        username = os.getenv("CSR_USERNAME")
        password = os.getenv("CSR_PASSWORD")
        if not username or not password:
            raise RuntimeError(
                "CSR_USERNAME and CSR_PASSWORD must be set (see .env.example)."
            )
        return cls(
            username=username,
            password=password,
            port=int(os.getenv("CSR_PORT", "443")),
            verify_ssl=os.getenv("CSR_VERIFY_SSL", "false").lower() == "true",
            timeout=float(os.getenv("CSR_TIMEOUT", "15.0")),
        )


class CsrClient:
    """Wraps a single CSR1000V RESTCONF endpoint.

    Construct once per router, then call ``await get_client()`` whenever you
    need an httpx.AsyncClient ready to talk RESTCONF.
    """

    def __init__(self, host: str, creds: CsrCredentials):
        self.host = host
        self.creds = creds
        self.base_url = f"https://{host}:{creds.port}/restconf"
        self._client: httpx.AsyncClient | None = None

    async def get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            logger.info("Opening RESTCONF client for %s", self.host)
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                auth=(self.creds.username, self.creds.password),
                verify=self.creds.verify_ssl,
                timeout=self.creds.timeout,
                headers={
                    "Accept": "application/yang-data+json",
                    "Content-Type": "application/yang-data+json",
                },
            )
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()


class CsrClientPool:
    """Cache of per-router CsrClient instances.

    The MCP server keeps one of these for the lifetime of the process so we
    don't reopen TLS connections on every tool call.
    """

    def __init__(self, creds: CsrCredentials | None = None):
        self.creds = creds or CsrCredentials.from_env()
        self._clients: dict[str, CsrClient] = {}

    def for_host(self, host: str) -> CsrClient:
        if host not in self._clients:
            self._clients[host] = CsrClient(host=host, creds=self.creds)
        return self._clients[host]

    async def close_all(self) -> None:
        for client in self._clients.values():
            await client.close()
        self._clients.clear()
