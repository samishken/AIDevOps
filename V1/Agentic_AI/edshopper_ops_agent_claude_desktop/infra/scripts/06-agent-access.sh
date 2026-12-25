#!/usr/bin/env bash
# Creates the agent's OWN read-only access: Kubernetes, CloudWatch Logs and Grafana. Run it again when the token expires (12 hours).
set -euo pipefail
INFRA="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "$INFRA/config.env"

ACCOUNT="$(aws sts get-caller-identity --query Account --output text)"
ROLE="${CLUSTER_NAME}-readonly"
SOURCE_PROFILE="${AWS_PROFILE:-default}"
[ "$SOURCE_PROFILE" != "edshopper-ops-readonly" ] || { echo "Unset AWS_PROFILE and use your own profile."; exit 1; }
umask 077
mkdir -p "$AGENT_HOME"

echo "1/4 Kubernetes: service account with read access to edshopper only"
kubectl apply -f "$INFRA/k8s/agent-rbac.yaml"
SERVER="$(aws eks describe-cluster --name "$CLUSTER_NAME" --region "$AWS_REGION" --query cluster.endpoint --output text)"
aws eks describe-cluster --name "$CLUSTER_NAME" --region "$AWS_REGION" --query cluster.certificateAuthority.data --output text | base64 --decode > "$AGENT_HOME/ca.crt"
KC="$AGENT_HOME/kubeconfig"
rm -f "$KC"
kubectl config --kubeconfig "$KC" set-cluster shop --server="$SERVER" --certificate-authority="$AGENT_HOME/ca.crt" --embed-certs=true >/dev/null
kubectl config --kubeconfig "$KC" set-credentials ops-agent --token="$(kubectl create token ops-agent -n "$NAMESPACE" --duration=12h)" >/dev/null
kubectl config --kubeconfig "$KC" set-context ops-agent --cluster=shop --user=ops-agent --namespace="$NAMESPACE" >/dev/null
kubectl config --kubeconfig "$KC" use-context ops-agent >/dev/null

echo "2/4 AWS: IAM role that can only read edshopper's logs"
aws iam get-role --role-name "$ROLE" >/dev/null 2>&1 || aws iam create-role --role-name "$ROLE" --assume-role-policy-document \
  "{\"Version\":\"2012-10-17\",\"Statement\":[{\"Effect\":\"Allow\",\"Principal\":{\"AWS\":\"arn:aws:iam::${ACCOUNT}:root\"},\"Action\":\"sts:AssumeRole\"}]}" >/dev/null
aws iam put-role-policy --role-name "$ROLE" --policy-name read-shop-logs --policy-document "$(cat <<JSON
{"Version":"2012-10-17","Statement":[
 {"Effect":"Allow","Action":["logs:DescribeLogGroups","logs:DescribeQueryDefinitions","logs:GetQueryResults","logs:StopQuery","logs:ListLogAnomalyDetectors","logs:ListAnomalies"],"Resource":"*"},
 {"Effect":"Allow","Action":["logs:StartQuery","logs:FilterLogEvents","logs:GetLogEvents","logs:DescribeLogStreams"],"Resource":"arn:aws:logs:${AWS_REGION}:${ACCOUNT}:log-group:/edshopper/*"}
]}
JSON
)"
aws configure set role_arn "arn:aws:iam::${ACCOUNT}:role/${ROLE}" --profile edshopper-ops-readonly
aws configure set source_profile "$SOURCE_PROFILE" --profile edshopper-ops-readonly
aws configure set region "$AWS_REGION" --profile edshopper-ops-readonly

echo "3/4 Grafana: a Viewer token"
kubectl -n monitoring port-forward svc/monitoring-grafana 3999:80 >/dev/null &
FORWARD=$!
trap 'kill $FORWARD 2>/dev/null || true' EXIT
sleep 4
GRAFANA_TOKEN="$(GRAFANA_PASSWORD="$(kubectl -n monitoring get secret monitoring-grafana -o jsonpath='{.data.admin-password}' | base64 --decode)" python3 - <<'PY'
import base64, json, os, time, urllib.request
auth = "Basic " + base64.b64encode(f"admin:{os.environ['GRAFANA_PASSWORD']}".encode()).decode()
def call(path, body=None):
    request = urllib.request.Request("http://127.0.0.1:3999" + path, data=json.dumps(body).encode() if body else None,
                                     headers={"Authorization": auth, "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(request, timeout=20))
found = call("/api/serviceaccounts/search?query=ops-agent")["serviceAccounts"]
account = found[0]["id"] if found else call("/api/serviceaccounts", {"name": "ops-agent", "role": "Viewer"})["id"]
print(call(f"/api/serviceaccounts/{account}/tokens", {"name": f"ops-agent-{int(time.time())}", "secondsToLive": 43200})["key"])
PY
)"

echo "4/4 Writing the agent's settings"
cat > "$AGENT_HOME/env" <<ENV
KUBECONFIG=$KC
SHOP_NAMESPACE=$NAMESPACE
AWS_PROFILE=edshopper-ops-readonly
AWS_REGION=$AWS_REGION
GRAFANA_URL=http://localhost:3000
GRAFANA_SERVICE_ACCOUNT_TOKEN=$GRAFANA_TOKEN
ENV
# GUARDRAIL: commands that Claude runs in the agent folder use the read-only identities too, not your admin ones
mkdir -p "$INFRA/../edshopper_ops_agent/.claude"
python3 - "$INFRA/../edshopper_ops_agent/.claude/settings.local.json" "$KC" "$AWS_REGION" <<'PY'
import json, os, sys
path, kubeconfig, region = sys.argv[1:]
settings = json.load(open(path)) if os.path.exists(path) else {}      # keep what is already in the file
settings.setdefault("env", {}).update(KUBECONFIG=kubeconfig, AWS_PROFILE="edshopper-ops-readonly", AWS_REGION=region)
json.dump(settings, open(path, "w"), indent=2)
PY

echo "Done. Check the limits:"
echo "  can list pods:     $(kubectl --kubeconfig "$KC" auth can-i list pods -n "$NAMESPACE" || true)"
echo "  can delete pods:   $(kubectl --kubeconfig "$KC" auth can-i delete pods -n "$NAMESPACE" || true)"
echo "  can read secrets:  $(kubectl --kubeconfig "$KC" auth can-i get secrets -n "$NAMESPACE" || true)"
