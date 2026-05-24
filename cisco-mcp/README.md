# cisco-csr-mcp

An MCP server that gives Claude Desktop direct, read/write RESTCONF access to
the CSR1000V routers in a Cisco Modeling Labs (CML) home lab.

It is the practical follow-on to **BRKDCN-2956** (Cisco Live EMEA 2026,
*AI Ops for your Cisco DC fabrics: How to Build a MCP Server from Scratch*).
The deck builds an ACI server; this project re-applies the same pattern,
narrowed to CSR1000V over RESTCONF.

## What this is

* A Python FastMCP server, async httpx under the hood.
* Talks RESTCONF (`/restconf/data/...`) with `application/yang-data+json`.
* HTTP Basic auth, self-signed certs tolerated by default (lab reality).
* Multi-router: an inventory file maps friendly names to IPs, and every tool
  takes a `router` argument.

## Layout

```
cisco-mcp/
├── pyproject.toml
├── inventory.example.yaml           # copy to inventory.yaml
├── .env.example                     # copy to .env
├── claude_desktop_config.example.json
├── src/cisco_csr_mcp/
│   ├── auth_manager.py              # CsrClient + CsrClientPool
│   ├── inventory.py                 # YAML inventory loader
│   └── server.py                    # FastMCP server + tools
└── examples/
    ├── 01_simple_server.py          # slide 35 of the deck
    ├── 02_weather_blocking.py       # slide 51
    └── 03_weather_async.py          # slide 56
```

## Tools the server exposes

| Tool | Verb | Purpose |
|------|------|---------|
| `list_routers` | (none) | Returns every router in `inventory.yaml`. Call this first. |
| `get_restconf` | GET | Reads any RESTCONF path on a router. |
| `get_running_config` | GET | Shortcut for `Cisco-IOS-XE-native:native`. |
| `list_interfaces` | GET | Returns configured + operational interface state. |
| `find_interface_by_ip` | GET | Walks interfaces looking for a given IPv4 address. |
| `patch_restconf` | PATCH | Merge a config change. The safe write verb. |
| `put_restconf` | PUT | Replace a subtree. Destructive at the target path. |
| `delete_restconf` | DELETE | Remove a configured resource. |

Tool descriptions in `server.py` are written for Claude, not for humans, because
the MCP host relies on them exclusively to pick the right tool.

## One-time setup

### 1. Enable RESTCONF on every CSR1000V

```text
conf t
 ip http secure-server
 restconf
 username admin privilege 15 secret cisco
end
write memory
```

Test it from the host that will run the MCP server:

```bash
curl -sk -u admin:cisco \
  -H 'Accept: application/yang-data+json' \
  https://<router-ip>/restconf/data/Cisco-IOS-XE-native:native/hostname
```

If that returns JSON, you're done with this step.

### 2. Install dependencies

This project uses [`uv`](https://docs.astral.sh/uv/). From `cisco-mcp/`:

```bash
uv sync
```

### 3. Create `.env` and `inventory.yaml`

```bash
cp .env.example .env
cp inventory.example.yaml inventory.yaml
```

Edit both. The `.env` holds lab-wide credentials; `inventory.yaml` lists each
router with a name and a reachable host.

### 4. Smoke-test with the MCP inspector

```bash
npx @modelcontextprotocol/inspector uv run --quiet cisco-csr-mcp
```

The inspector opens in a browser. Hit `list_routers`, then `get_running_config`
on one of them. If JSON comes back you're good.

### 5. Wire it into Claude Desktop

Open the config file:

* macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
* Windows: `%APPDATA%\Claude\claude_desktop_config.json`

Add the block from `claude_desktop_config.example.json`, replacing the path.
Quit and reopen Claude Desktop. The tools show up under the "MCP" icon.

## Things to know

* **Writes go through.** `patch_restconf`, `put_restconf`, and `delete_restconf`
  apply config to a live router. The descriptions tell Claude to prefer PATCH
  and to confirm before DELETE, but Claude does what its model decides. Don't
  point this at a router you care about until you trust the workflow.
* **Self-signed certs.** `CSR_VERIFY_SSL=false` is the default. Flip it to
  `true` if your routers have proper certs.
* **STDIO transport only.** This server is intentionally local-only. If you
  want HTTP streaming, that's a separate FastMCP transport and a different
  threat model.

## Where to look in the deck

The screenshots in BRKDCN-2956 map roughly like this:

| Deck slide | Project file |
|------------|--------------|
| 35 - `simpleServer.py` | `examples/01_simple_server.py` |
| 51 - blocking weather | `examples/02_weather_blocking.py` |
| 56 - async weather | `examples/03_weather_async.py` |
| 59 - `auth_manager.py` (APIC) | `src/cisco_csr_mcp/auth_manager.py` |
| 60 - `APICmcp` server | `src/cisco_csr_mcp/server.py` |
| 65 - second tool (filtered query) | `find_interface_by_ip` in `server.py` |
