# Teaching examples (from BRKDCN-2956)

These three files trace the build-up that Chris Paggen walks through in the
Cisco Live deck before introducing the Cisco-specific MCP server. They are
intentionally tiny: each one isolates a single concept.

| File | Slide | Concept |
|------|-------|---------|
| `01_simple_server.py` | 35 | The minimum FastMCP server: one decorated function exposed as a tool. |
| `02_weather_blocking.py` | 51 | A tool that calls an external REST API using a blocking HTTP client. |
| `03_weather_async.py` | 56 | The same tool rewritten with `httpx.AsyncClient` so FastMCP can run calls concurrently. |

## Running an example

The whole project is managed with `uv`, so from the `cisco-mcp/` directory:

```bash
uv run python examples/01_simple_server.py
```

The server speaks JSON-RPC 2.0 over STDIO. To poke at it interactively, point
the MCP inspector at it:

```bash
npx @modelcontextprotocol/inspector uv run --quiet python examples/01_simple_server.py
```

## How these examples relate to the real server

The production server under `src/cisco_csr_mcp/` is the same shape as
`03_weather_async.py`, just with several tools and a small auth manager bolted
on. If you can read example 3, you can read the real server.
