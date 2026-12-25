#!/usr/bin/env bash
# Opens Grafana: http://localhost:3000. Keep it running while the agent works.
set -euo pipefail
INFRA="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$INFRA/config.env"

echo "Grafana: http://localhost:3000   user: admin"
echo "Password:  kubectl -n monitoring get secret monitoring-grafana -o jsonpath='{.data.admin-password}' | base64 --decode"
kubectl -n monitoring port-forward svc/monitoring-grafana 3000:80
