# claude-code-mcp

A workspace for building Model Context Protocol (MCP) servers that let Claude
Desktop drive real infrastructure. The first project here is a Python MCP
server that talks RESTCONF to Cisco CSR1000V routers in a Cisco Modeling Labs
(CML) home lab.

## What's inside

| Path | What it is |
|------|------------|
| [`cisco-mcp/`](cisco-mcp/) | The actual MCP server. FastMCP, 8 tools (read + write), STDIO and HTTP transports, double-clickable demo launcher. Start here. |
| [`cisco-mcp/infographic.html`](cisco-mcp/infographic.html) | Visual walkthrough of how the server is built, including the STDIO-to-HTTP bridge pattern that lets you demo a local server as if it were remote. |
| [`cisco-mcp/examples/`](cisco-mcp/examples/) | Three progressive teaching examples: a minimal FastMCP server, a blocking REST tool, and the async rewrite. |

## Quick start

```bash
cd cisco-mcp
uv sync
cp .env.example .env                            # then edit for your routers
cp inventory.example.yaml inventory.yaml        # then edit with your CML lab
uv run cisco-csr-mcp --transport http           # demo mode, manual lifecycle
```

Full setup, the Claude Desktop wiring, and the demo workflow are documented in
[`cisco-mcp/README.md`](cisco-mcp/README.md) and the infographic.

## What this project shows

- A clean FastMCP server structure that scales beyond a toy example: an auth
  manager that pools per-router httpx clients, a typed inventory loader, and a
  server module whose tools have docstrings written for the LLM.
- Two transport modes from the same codebase: STDIO (the default Claude
  Desktop pattern) and HTTP (a long-lived process you start and stop yourself,
  proxied through `mcp-remote` so Claude Desktop sees it as a local connector).
- A real demo lifecycle, including the order-of-operations gotchas (server
  first, then Claude Desktop) and the `stateless_http=True` setting that
  `mcp-remote` needs.

## License

No license file yet. Treat as all-rights-reserved until one is added. If you
want to reuse code from here, open an issue.
