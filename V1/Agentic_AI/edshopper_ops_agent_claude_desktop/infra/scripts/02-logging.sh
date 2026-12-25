#!/usr/bin/env bash
# CloudWatch log group, an IAM role for Fluent Bit, and Fluent Bit itself.
set -euo pipefail
INFRA="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$INFRA/config.env"

ROLE="${CLUSTER_NAME}-fluent-bit"
ACCOUNT="$(aws sts get-caller-identity --query Account --output text)"

aws logs create-log-group --log-group-name "$LOG_GROUP" --region "$AWS_REGION" 2>/dev/null || echo "Log group already exists."
aws logs put-retention-policy --log-group-name "$LOG_GROUP" --retention-in-days "$LOG_RETENTION_DAYS" --region "$AWS_REGION"

aws iam get-role --role-name "$ROLE" >/dev/null 2>&1 || aws iam create-role --role-name "$ROLE" --assume-role-policy-document \
  '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"pods.eks.amazonaws.com"},"Action":["sts:AssumeRole","sts:TagSession"]}]}' >/dev/null
aws iam put-role-policy --role-name "$ROLE" --policy-name write-shop-logs --policy-document \
  "{\"Version\":\"2012-10-17\",\"Statement\":[{\"Effect\":\"Allow\",\"Action\":[\"logs:CreateLogStream\",\"logs:PutLogEvents\",\"logs:DescribeLogStreams\"],\"Resource\":\"arn:aws:logs:${AWS_REGION}:${ACCOUNT}:log-group:${LOG_GROUP}:*\"}]}"

aws eks create-pod-identity-association --cluster-name "$CLUSTER_NAME" --namespace logging --service-account fluent-bit \
  --role-arn "arn:aws:iam::${ACCOUNT}:role/${ROLE}" --region "$AWS_REGION" >/dev/null 2>&1 || echo "Pod identity association already exists."
sleep 10                                    # a new IAM role takes a few seconds to be usable

helm upgrade --install fluent-bit aws-for-fluent-bit --repo https://aws.github.io/eks-charts --version 0.2.1 \
  --namespace logging --create-namespace -f "$INFRA/helm/fluent-bit-values.yaml" --set cloudWatchLogs.region="$AWS_REGION" --wait
kubectl -n logging get pods
