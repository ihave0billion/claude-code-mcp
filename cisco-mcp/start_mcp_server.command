#!/bin/bash
# Double-clickable launcher for the demo workflow.
#
# On macOS, .command files open in Terminal.app on double-click. The server
# runs in the foreground so you can see every tool call. Ctrl+C stops it,
# Cmd+Q on Terminal also stops it.

set -e
cd "$(dirname "$0")"

PORT="${MCP_PORT:-8765}"
HOST="${MCP_HOST:-127.0.0.1}"
PATH_="${MCP_PATH:-/mcp}"
URL="http://${HOST}:${PORT}${PATH_}"

# Use the absolute uv path so this works even when launched with a minimal PATH.
UV_BIN="$(command -v uv || true)"
if [ -z "$UV_BIN" ]; then
    if [ -x /opt/homebrew/bin/uv ]; then
        UV_BIN=/opt/homebrew/bin/uv
    elif [ -x /usr/local/bin/uv ]; then
        UV_BIN=/usr/local/bin/uv
    else
        echo "ERROR: uv is not installed or not on PATH."
        echo "Install with:  curl -LsSf https://astral.sh/uv/install.sh | sh"
        echo "Press any key to close this window."
        read -n 1
        exit 1
    fi
fi

clear
cat <<EOF
================================================================
  Cisco CSR MCP Server (HTTP / demo mode)
================================================================

  Endpoint:  ${URL}
  Routers:   loaded from inventory.yaml

  Claude Desktop reaches this server through an STDIO bridge,
  NOT through the Connectors UI (that one rejects localhost).
  Make sure claude_desktop_config.json contains:

      "cisco-csr": {
        "command": "/opt/homebrew/bin/npx",
        "args": ["-y", "mcp-remote", "${URL}", "--allow-http"]
      }

  See claude_desktop_config.bridge.example.json for the full file.

  Press Ctrl+C in this window to stop the server.

================================================================

EOF

exec "$UV_BIN" run cisco-csr-mcp --transport http --host "$HOST" --port "$PORT" --path "$PATH_"
