#!/usr/bin/env bash
# Everything, in order. About 30 minutes, mostly the cluster.
set -euo pipefail
INFRA="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$INFRA/config.env"

for step in 01-cluster 02-logging 03-monitoring 04-build-push 05-deploy 06-agent-access; do
  echo; echo "=== $step ==="
  "$INFRA/scripts/$step.sh"
done
echo
echo "Ready. In two terminals run:  scripts/shop.sh   and   scripts/grafana.sh"
echo "It costs money while it runs. When you are done: scripts/down.sh"
