"""Router inventory loaded from a YAML file.

The file looks like::

    routers:
      - name: csr1
        host: 192.168.10.11
        description: ...

Names are the identifier Claude uses in tool calls. Hosts are IPs or DNS names
the MCP server can reach.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Router:
    name: str
    host: str
    description: str = ""


class Inventory:
    def __init__(self, routers: list[Router]):
        self._by_name: dict[str, Router] = {}
        for router in routers:
            if router.name in self._by_name:
                raise ValueError(f"Duplicate router name in inventory: {router.name}")
            self._by_name[router.name] = router

    def __iter__(self):
        return iter(self._by_name.values())

    def __len__(self) -> int:
        return len(self._by_name)

    def names(self) -> list[str]:
        return list(self._by_name.keys())

    def get(self, name: str) -> Router:
        try:
            return self._by_name[name]
        except KeyError:
            known = ", ".join(self._by_name) or "(none)"
            raise KeyError(
                f"Router '{name}' not in inventory. Known routers: {known}"
            ) from None

    def as_list(self) -> list[dict]:
        return [
            {"name": r.name, "host": r.host, "description": r.description}
            for r in self._by_name.values()
        ]


def load_inventory(path: str | Path | None = None) -> Inventory:
    """Load inventory from YAML.

    Resolution order: explicit ``path`` arg, ``CSR_INVENTORY`` env var,
    then ``inventory.yaml`` in the current working directory.
    """
    resolved = Path(path or os.getenv("CSR_INVENTORY", "inventory.yaml"))
    if not resolved.is_file():
        raise FileNotFoundError(
            f"Inventory file not found at {resolved.resolve()}. "
            "Copy inventory.example.yaml to inventory.yaml and edit it."
        )

    with resolved.open() as f:
        data = yaml.safe_load(f) or {}

    raw_routers = data.get("routers")
    if not isinstance(raw_routers, list) or not raw_routers:
        raise ValueError(
            f"{resolved}: expected a non-empty 'routers' list at the top level."
        )

    routers: list[Router] = []
    for entry in raw_routers:
        name = entry.get("name")
        host = entry.get("host")
        if not name or not host:
            raise ValueError(
                f"{resolved}: every router needs both 'name' and 'host' "
                f"(got {entry!r})."
            )
        routers.append(
            Router(name=name, host=host, description=entry.get("description", ""))
        )

    return Inventory(routers)
