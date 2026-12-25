#!/usr/bin/env bash
# Switches real problems on, so the agent has something to find.
set -euo pipefail
INFRA="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$INFRA/config.env"

case "${1:-}" in
  payment-errors) kubectl -n "$NAMESPACE" set env deploy/payment PAYMENT_FAIL_RATE=0.6 ;;     # errors in the logs
  oom)            kubectl -n "$NAMESPACE" set env deploy/cart LEAK_MB_PER_SECOND=3 ;;         # OOMKilled, then CrashLoopBackOff
  cpu)            kubectl -n "$NAMESPACE" set env deploy/catalog BURN_CPU=2 ;;                # CPU at its limit
  bad-release)    kubectl -n "$NAMESPACE" set image deploy/payment payment=nginx:1.99.99 ;;   # ImagePullBackOff, old pods keep serving
  reset)          "$INFRA/scripts/05-deploy.sh" ;;
  *) echo "usage: faults.sh payment-errors | oom | cpu | bad-release | reset"; exit 1 ;;
esac
