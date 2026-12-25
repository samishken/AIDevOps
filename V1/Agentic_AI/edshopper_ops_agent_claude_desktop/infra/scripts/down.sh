#!/usr/bin/env bash
# Deletes everything these scripts created.
set -euo pipefail
INFRA="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$INFRA/config.env"

echo "This deletes the cluster $CLUSTER_NAME, the log group $LOG_GROUP (with its logs), the ECR repo $ECR_REPO,"
echo "the IAM roles ${CLUSTER_NAME}-fluent-bit and ${CLUSTER_NAME}-readonly, and $AGENT_HOME."
read -r -p "Type the cluster name to confirm: " CONFIRM
[ "$CONFIRM" = "$CLUSTER_NAME" ] || { echo "Does not match. Nothing deleted."; exit 1; }

eksctl delete cluster --name "$CLUSTER_NAME" --region "$AWS_REGION"
aws logs delete-log-group --log-group-name "$LOG_GROUP" --region "$AWS_REGION" || true
aws ecr delete-repository --repository-name "$ECR_REPO" --force --region "$AWS_REGION" >/dev/null || true
for pair in "${CLUSTER_NAME}-fluent-bit:write-shop-logs" "${CLUSTER_NAME}-readonly:read-shop-logs"; do
  aws iam delete-role-policy --role-name "${pair%%:*}" --policy-name "${pair##*:}" || true
  aws iam delete-role --role-name "${pair%%:*}" || true
done
rm -rf "$AGENT_HOME"
# Takes back the three settings that 06-agent-access.sh added, and keeps the rest of the file
python3 - "$INFRA/../edshopper_ops_agent/.claude/settings.local.json" <<'PY'
import json, os, sys
path = sys.argv[1]
if os.path.exists(path):
    settings = json.load(open(path))
    for key in ("KUBECONFIG", "AWS_PROFILE", "AWS_REGION"):
        settings.get("env", {}).pop(key, None)
    json.dump(settings, open(path, "w"), indent=2)
PY
echo "Done. The profile edshopper-ops-readonly is still in ~/.aws/config; remove it if you like."
