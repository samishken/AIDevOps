#!/usr/bin/env bash
# Creates the EKS cluster in your account's default VPC (no new VPC, no NAT gateway). Fine for a demo, not a production layout.
set -euo pipefail
INFRA="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$INFRA/config.env"

for cmd in aws eksctl kubectl helm docker python3; do
  command -v "$cmd" >/dev/null || { echo "Missing tool: $cmd"; exit 1; }
done
# Check now, not after 25 minutes: 04-build-push.sh needs a running Docker engine, not just the docker command.
docker info >/dev/null 2>&1 || { echo "Docker is not running. Start Docker Desktop, then run this again."; exit 1; }
aws sts get-caller-identity >/dev/null || { echo "AWS login is not working. Check AWS_PROFILE."; exit 1; }

if eksctl get cluster --name "$CLUSTER_NAME" --region "$AWS_REGION" >/dev/null 2>&1; then
  echo "Cluster $CLUSTER_NAME already exists. Updating kubeconfig only."
  aws eks update-kubeconfig --name "$CLUSTER_NAME" --region "$AWS_REGION"
  exit 0
fi

VPC_ID="$(aws ec2 describe-vpcs --region "$AWS_REGION" --filters Name=isDefault,Values=true --query 'Vpcs[0].VpcId' --output text)"
[ "$VPC_ID" != "None" ] || { echo "No default VPC. Create one: aws ec2 create-default-vpc --region $AWS_REGION"; exit 1; }
SUBNETS="$(aws ec2 describe-subnets --region "$AWS_REGION" --filters Name=vpc-id,Values="$VPC_ID" Name=default-for-az,Values=true \
  --query 'sort_by(Subnets,&AvailabilityZone)[0:2].[AvailabilityZone,SubnetId]' --output text)"
AZ1="$(echo "$SUBNETS" | sed -n 1p | awk '{print $1}')"; SUBNET1="$(echo "$SUBNETS" | sed -n 1p | awk '{print $2}')"
AZ2="$(echo "$SUBNETS" | sed -n 2p | awk '{print $1}')"; SUBNET2="$(echo "$SUBNETS" | sed -n 2p | awk '{print $2}')"

cat > "$INFRA/.rendered-cluster.yaml" <<YAML
apiVersion: eksctl.io/v1alpha5
kind: ClusterConfig
metadata:
  name: ${CLUSTER_NAME}
  region: ${AWS_REGION}
  version: "${K8S_VERSION}"
vpc:
  id: ${VPC_ID}
  subnets:
    public:
      ${AZ1}: { id: ${SUBNET1} }
      ${AZ2}: { id: ${SUBNET2} }
# EKS Auto Mode: AWS picks, launches, patches and replaces the nodes (Karpenter-based), and runs the
# VPC CNI, kube-proxy, CoreDNS, EBS CSI, load balancer controller and Pod Identity agent for you,
# so there is no node group and no addons list. The built-in pools: general-purpose for workloads, system for add-ons.
autoModeConfig:
  enabled: true
  nodePools: [general-purpose, system]
YAML

echo "Creating the cluster (usually 15 to 20 minutes)..."
eksctl create cluster -f "$INFRA/.rendered-cluster.yaml"
aws eks update-kubeconfig --name "$CLUSTER_NAME" --region "$AWS_REGION"
kubectl get nodes   # Auto Mode adds nodes only when pods need them, so this can be empty until 02-logging.sh
