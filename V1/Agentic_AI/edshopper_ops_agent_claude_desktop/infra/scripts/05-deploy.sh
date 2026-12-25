#!/usr/bin/env bash
# Deploys edshopper. Run it again at any time to switch every fault off.
set -euo pipefail
INFRA="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$INFRA/config.env"

ACCOUNT="$(aws sts get-caller-identity --query Account --output text)"
IMAGE="${ACCOUNT}.dkr.ecr.${AWS_REGION}.amazonaws.com/${ECR_REPO}:${IMAGE_TAG}"

kubectl apply -f "$INFRA/k8s/namespace.yaml"
sed "s|image: IMAGE|image: ${IMAGE}|" "$INFRA/k8s/shop.yaml" | kubectl apply -f -
kubectl apply -f "$INFRA/k8s/servicemonitor.yaml"
for name in web catalog cart payment traffic; do
  kubectl -n "$NAMESPACE" rollout status deploy/"$name" --timeout=180s
done
kubectl -n "$NAMESPACE" get pods
