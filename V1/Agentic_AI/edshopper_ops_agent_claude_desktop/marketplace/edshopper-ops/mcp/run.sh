#!/usr/bin/env bash
# Starts one MCP server with the agent's read-only credentials, read from ~/.edshopper-ops/env.
ENV_FILE="$HOME/.edshopper-ops/env"
set -a; source "$ENV_FILE"; set +a
export PATH="$PATH:/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin"     # the desktop app starts with a short PATH
export FASTMCP_LOG_LEVEL=ERROR

case "$1" in
  k8s)        exec uv run --quiet --with 'mcp>=2,<3' --with kubernetes python "$(dirname "$0")/k8s_mcp_server.py" ;;
  grafana)    exec uvx mcp-grafana==2.2.0 --disable-write ;;          # official Grafana server, writes switched off
  cloudwatch) exec uvx awslabs.cloudwatch-mcp-server==0.3.2 ;;        # official AWS server
esac