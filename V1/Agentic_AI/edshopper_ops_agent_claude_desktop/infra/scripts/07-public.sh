#!/usr/bin/env bash
# Opens edshopper on the nodes' public IPs at port 30080, reachable from YOUR current IP only. Run it again if your IP changes.
set -euo pipefail
INFRA="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$INFRA/config.env"

kubectl apply -f "$INFRA/k8s/web-public.yaml"
SG="$(aws eks describe-cluster --name "$CLUSTER_NAME" --region "$AWS_REGION" --query cluster.resourcesVpcConfig.clusterSecurityGroupId --output text)"
MY_IP="$(curl -s https://checkip.amazonaws.com)"
aws ec2 authorize-security-group-ingress --region "$AWS_REGION" --group-id "$SG" \
  --ip-permissions "IpProtocol=tcp,FromPort=30080,ToPort=30080,IpRanges=[{CidrIp=${MY_IP}/32,Description=edshopper-web-public}]" >/dev/null 2>&1 \
  || echo "Rule for $MY_IP already exists."
echo "edshopper is open to $MY_IP at:"
kubectl get nodes -o jsonpath='{range .items[*]}  http://{.status.addresses[?(@.type=="ExternalIP")].address}:30080{"\n"}{end}'
