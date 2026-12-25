#!/usr/bin/env bash
# Opens edshopper on your laptop only: http://localhost:8080
set -euo pipefail
INFRA="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$INFRA/config.env"

echo "Shop: http://localhost:8080   (Ctrl+C to stop)"
kubectl -n "$NAMESPACE" port-forward svc/web 8080:8080
