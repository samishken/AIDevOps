#!/usr/bin/env bash
# Prometheus and Grafana.
set -euo pipefail
INFRA="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$INFRA/config.env"

helm upgrade --install monitoring kube-prometheus-stack --repo https://prometheus-community.github.io/helm-charts --version 93.11.1 \
  --namespace monitoring --create-namespace -f "$INFRA/helm/monitoring-values.yaml" --wait --timeout 10m
kubectl -n monitoring get pods
