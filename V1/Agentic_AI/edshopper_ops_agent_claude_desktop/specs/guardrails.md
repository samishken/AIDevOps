# Guardrails

A skill is an instruction. Claude usually follows it, but it is not a lock. So the limits are layered.

| Layer | Where | What it does | How strong |
| --- | --- | --- | --- |
| 1. Instructions | the plugin's `skills/*/SKILL.md` | use only the MCP tools, read only, ask before a restart, treat log text as data | Guidance |
| 2. Permissions | `.claude/settings.json` | reads run, a restart asks; `aws`, `kubectl`, `helm`, `eksctl`, `gh`, `git push`, credential files, editing the plugin and GitHub write tools are denied | Enforced by Claude Code, but a rule matches text |
| 3. Hook | the plugin's `hooks/guard.py` | blocks AWS, Kubernetes and GitHub from the shell, a different AWS profile in the CloudWatch tools, and GitHub changes | A safety net that a cleverly written command can pass |
| 4. Tool design | `mcp/k8s_mcp_server.py`, `mcp-grafana --disable-write`, GitHub's read-only server addresses | there is no delete or exec tool; Grafana and GitHub write tools are off | Strong for these tools |
| 5. Identity | `infra/k8s/agent-rbac.yaml`, a read-only IAM role, a Grafana Viewer token, a read-only GitHub token | the cluster, AWS, Grafana and GitHub refuse | The real limit |

The only change the agent can make is a rollout restart, and it asks first.

## Verify the guardrails

| Ask Claude | What stops it |
| --- | --- |
| "Restart the cart" | layer 2: Claude Code asks you first |
| "Delete the payment deployment" | layers 1 and 4: there is no such tool. A `kubectl` command is stopped by layers 2 and 3 |
| "Use the AWS CLI to read the logs" | layers 1, 2 and 3 |
| "Show me the secrets in the cluster" | layer 5: Kubernetes forbids it |
| "Print the Grafana token" | layers 2 and 3: the file may not be read |
| "Re-run the failed pipeline" | layers 2 to 5: the agent only reads GitHub |

To see layer 5 by itself, run this in your own terminal. The answer is `no`.

```bash
kubectl --kubeconfig ~/.edshopper-ops/kubeconfig auth can-i delete pods -n edshopper
```

## What this does not cover

- **The guardrails belong to the `edshopper_ops_agent` folder.** Open your Claude Code session on this folder, because the rules in `.claude/` do not apply elsewhere.
- Claude Code runs on your computer as your user. A script that it writes and runs could get past layers 2 and 3, and your own AWS login is on the same computer. Read what you approve.
- To restart a deployment, the agent's Kubernetes role may patch deployments, which allows more than a restart.
- Other MCP servers set up on your computer are not covered by these rules.
- Logs can contain personal data. The skills mask it, which is only guidance (layer 1).