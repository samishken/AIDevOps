# edshopper Operations Agent

An AI **Operations Agent** built on Claude Code that watches a small online store, **edshopper**, running on **Amazon EKS**.
You ask it in plain words ("Why can't customers pay?", "Is edshopper healthy?", "Why did the last pipeline fail?") and it answers
with evidence from Kubernetes, Prometheus/Grafana, CloudWatch Logs and GitHub Actions. It only reads and changes nothing,
except a deployment restart that you approve.

The project has three parts:

| Part | Folder | What it is |
| --- | --- | --- |
| **Platform** | [`infra/`](infra/README.md) | The store on EKS, with logs, metrics and fault switches, built by shell scripts (eksctl, Helm, kubectl) |
| **Agent** | [`marketplace/edshopper-ops/`](marketplace/edshopper-ops) | A Claude Code plugin: 5 MCP servers, 4 skills and a guard hook |
| **Specs** | [`specs/`](specs) | What the agent must do and how we know it works: the acceptance tests |

---

## Contents

1. [Architecture](#architecture)
2. [Folder layout](#folder-layout)
3. [What you need](#what-you-need)
4. [Quick start](#quick-start)
5. [Using the agent](#using-the-agent)
6. [Breaking the app on purpose](#breaking-the-app-on-purpose)
7. [The platform in detail](#the-platform-in-detail)
8. [The agent in detail](#the-agent-in-detail)
9. [Guardrails](#guardrails)
10. [Specs and roadmap](#specs-and-roadmap)
11. [Cost and cleanup](#cost-and-cleanup)
12. [Troubleshooting](#troubleshooting)

---

## Architecture

```text
                          ┌───────────────────────────── Amazon EKS (Auto Mode), us-east-1 ─────────────────────────────┐
 customers / traffic ───▶ │  namespace edshopper:  web ─▶ catalog · cart · payment        traffic (simulated shoppers)  │
 (NodePort 30080, your IP)│        │ logs (stdout, JSON)             │ /metrics                                          │
                          │        ▼                                 ▼                                                    │
                          │  logging: Fluent Bit ──▶ CloudWatch Logs /edshopper/app      monitoring: Prometheus ─▶ Grafana │
                          └──────────────────────────────────────────────────────────────────────────────────────────────┘
                                   ▲ read-only service account      ▲ read-only IAM role        ▲ Viewer token (port-forward)
                                   │                                │                           │
 ┌──────────── your Mac ───────────┴────────────────────────────────┴───────────────────────────┴──────────────────────┐
 │  Claude Code  +  plugin edshopper-ops                                                                               │
 │    MCP servers:  k8s (ours) · grafana (mcp-grafana, writes off) · cloudwatch (awslabs) · github · github-prs (read) │
 │    skills:       health-check · investigate · logs · health-page                                                   │
 │    guard hook:   blocks aws/kubectl/helm/eksctl/gh from the shell, other AWS profiles, GitHub writes                │
 └─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┘
```

**How a question flows:** you ask Claude Code, a skill tells Claude how to investigate, Claude calls the MCP tools with the agent's own
read-only identities, and the answer cites evidence (a pod status, a metric with its time, a log line). The `health-page` skill can also
publish the result as a shareable page.

---

## Folder layout

```text
edshopper_ops_agent_claude_desktop/
├── README.md                         ← this file
├── .claude/
│   ├── settings.json                 ← permissions (allow / ask / deny) and the enabled plugin, shared
│   └── settings.local.json           ← the agent's KUBECONFIG, AWS_PROFILE and region, written by 06-agent-access.sh
├── infra/                            ← the platform (see infra/README.md)
│   ├── config.env                    ← cluster name, region, Kubernetes version, image tag, log group
│   ├── app/                          ← edshopper: one FastAPI image, five roles (web, catalog, cart, payment, traffic)
│   ├── k8s/                          ← namespace, the shop, ServiceMonitor, agent RBAC, public NodePort service
│   ├── helm/                         ← values for Fluent Bit and kube-prometheus-stack
│   └── scripts/                      ← 01…07 build steps, up.sh, down.sh, faults.sh, shop.sh, grafana.sh
├── marketplace/                      ← a local Claude Code plugin marketplace
│   ├── .claude-plugin/marketplace.json
│   └── edshopper-ops/                ← the plugin
│       ├── .claude-plugin/plugin.json   ← name, version 1.2.0, userConfig (github_token, github_repo)
│       ├── .mcp.json                 ← the five MCP servers
│       ├── mcp/run.sh                ← starts a server with the agent's credentials from ~/.edshopper-ops/env
│       ├── mcp/k8s_mcp_server.py     ← our Kubernetes MCP server
│       ├── hooks/                    ← hooks.json and guard.py (PreToolUse guardrail)
│       └── skills/                   ← health-check, investigate, logs, health-page
├── specs/                            ← spec.md, guardrails.md, github-pipeline-monitor.md, rightsizing-report.md
└── reports/                          ← health pages and reports the agent writes (not in git)
```

---

## What you need

- macOS or Linux (on Windows, use WSL 2: see [infra/README.md](infra/README.md#on-windows))
- An AWS account with a **default VPC** in your region, and an AWS CLI profile that can create EKS clusters, IAM roles, ECR repositories
  and log groups
- `aws`, `eksctl` (0.221 or later), `kubectl`, `helm`, `python3`, Docker (running), and `uv` (for the MCP servers)
- [Claude Code](https://code.claude.com/docs/en/setup)
- Optional: a GitHub **fine-grained, read-only** token for the GitHub servers

---

## Quick start

### 1. Build the platform (about 30 minutes)

```bash
cd infra
export AWS_PROFILE=<your-admin-profile>      # for example devops-infra
./scripts/up.sh                              # runs 01-cluster … 06-agent-access in order
```

Check `infra/config.env` first: region (`us-east-1`) and Kubernetes version (`1.36`; `1.37` also works).

### 2. Open the store and Grafana

Two terminals, from `infra/`, left open:

```bash
./scripts/shop.sh        # edshopper → http://localhost:8080
./scripts/grafana.sh     # Grafana   → http://localhost:3000  (user admin; the script prints how to get the password)
```

Optional, to open the store from your browser by the nodes' public IPs (only your current IP is allowed):

```bash
./scripts/07-public.sh   # prints http://<node-ip>:30080   (use http://, not https://)
```

### 3. Install the agent plugin

From this folder (the plugin is installed for this project only):

```bash
claude plugin marketplace add ./marketplace
claude plugin install edshopper-ops@edshopper-marketplace --scope project
```

### 4. Connect GitHub (optional)

Create a fine-grained token at <https://github.com/settings/personal-access-tokens/new>: only your repository, with **Actions**,
**Contents** and **Pull requests** set to **Read-only**. Then, inside Claude Code:

```text
/plugin configure edshopper-ops@edshopper-marketplace
```

Enter the token and the default repository (`owner/name`). The token is stored in your keychain, never in a file in this repo.

### 5. Check that everything connects

```bash
claude plugin list       # edshopper-ops … ✔ enabled
claude mcp list          # plugin:edshopper-ops:k8s / grafana / cloudwatch / github / github-prs … ✔ Connected
```

Run both **from this folder**. Elsewhere the plugin shows as disabled, because it is installed with project scope.

---

## Using the agent

Start Claude Code in this folder (keep `grafana.sh` running) and ask:

| Ask | What happens |
| --- | --- |
| "Is edshopper healthy?" | `health-check`: pods, restarts, CPU and memory against `thresholds.md`, 5xx rate, a table of the four services |
| "Customers say they cannot pay. Why?" | `investigate`: follows web → payment, quotes the error from the logs, shows the error rate |
| "A customer got reference `ab12cd34`. What happened?" | `logs`: finds that request in every service's logs |
| "Show errors in the last 15 minutes" | `logs`: CloudWatch Logs Insights query and a summary |
| "Create the health page" | `health-page`: builds an HTML page from tool results and publishes it as a private artifact |
| "Restart the cart" | the `restart_deployment` tool, after you approve it |
| "List the latest GitHub Actions runs" / "Why is my PR red?" | the read-only GitHub servers |

Useful commands inside Claude Code: `/mcp` (servers and tools), `/plugin` (plugin status and configuration), `/hooks`, `/permissions`.

---

## Breaking the app on purpose

From `infra/`, switch a fault on, wait 3 to 5 minutes, then ask the agent what is wrong:

| Command | What breaks | A good answer mentions |
| --- | --- | --- |
| `./scripts/faults.sh payment-errors` | 60% of payments time out | the payment service, `payment gateway timeout`, the error rate |
| `./scripts/faults.sh oom` | the cart leaks memory | OOMKilled, the memory limit, that a restart will not fix a leak |
| `./scripts/faults.sh cpu` | the catalog burns CPU | the catalog at its CPU limit, from Prometheus |
| `./scripts/faults.sh bad-release` | payment gets an image that does not exist | ImagePullBackOff, the image tag, the old pods still serving |
| `./scripts/faults.sh reset` | everything back to normal | |

The full acceptance tests are in [specs/spec.md](specs/spec.md#acceptance-tests).

---

## The platform in detail

| Step | Script | Creates |
| --- | --- | --- |
| 1 | `01-cluster.sh` | EKS cluster `edshopper-ops` in **Auto Mode** (`general-purpose` and `system` node pools) in the default VPC's public subnets. AWS runs the nodes, VPC CNI, CoreDNS, kube-proxy, EBS CSI and the Pod Identity agent. |
| 2 | `02-logging.sh` | Log group `/edshopper/app` (3 days), IAM role `edshopper-ops-fluent-bit` linked by **EKS Pod Identity**, Fluent Bit (reads only the `edshopper` namespace's logs) |
| 3 | `03-monitoring.sh` | kube-prometheus-stack: Prometheus (2 days) and Grafana; Alertmanager off |
| 4 | `04-build-push.sh` | ECR repository `edshopper-ops-shop`, the app image (`linux/amd64`) tagged with `IMAGE_TAG` |
| 5 | `05-deploy.sh` | the four services and the traffic generator, and a ServiceMonitor so Prometheus scrapes `/metrics` |
| 6 | `06-agent-access.sh` | the agent's own identities, valid **12 hours** (see below) |
| 7 | `07-public.sh` | optional: NodePort service `web-public` on port 30080, opened in the cluster security group for your IP only |

**The app.** One image, five roles chosen by `SERVICE`. It writes JSON log lines and exposes `shop_requests_total` and other metrics.
Each failed checkout shows a **Reference** code that appears in the logs of every service that handled the request.
The traffic generator places simulated orders all the time; no real money is involved.

**The agent's identities** (from `06-agent-access.sh`):

| System | Identity | Can |
| --- | --- | --- |
| Kubernetes | service account `ops-agent` | read pods, logs, events, services, deployments and replica sets in `edshopper`; patch deployments (for a restart) |
| AWS | IAM role `edshopper-ops-readonly`, profile `edshopper-ops-readonly` | read CloudWatch Logs under `/edshopper/` |
| Grafana | service account `ops-agent` | Viewer |

They are written to `~/.edshopper-ops/` (kubeconfig, CA, `env`) and to `.claude/settings.local.json`. Run `06-agent-access.sh` again when
they expire, then restart Claude Code.

---

## The agent in detail

### MCP servers (`marketplace/edshopper-ops/.mcp.json`)

| Server | Runs | Tools (examples) |
| --- | --- | --- |
| `k8s` | ours, `mcp/k8s_mcp_server.py` (Python, `uv`) | `list_deployments`, `list_pods`, `get_pod_logs`, `get_events`, `restart_deployment` (asks first) |
| `grafana` | `mcp-grafana==2.2.0 --disable-write` | `query_prometheus`, `list_datasources`, `search_dashboards`, … |
| `cloudwatch` | `awslabs.cloudwatch-mcp-server==0.3.2` | `describe_log_groups`, `execute_log_insights_query`, `analyze_log_group`, … |
| `github` | GitHub's remote server, Actions, read-only | `actions_list`, `actions_get`, `get_job_logs` |
| `github-prs` | GitHub's remote server, pull requests, read-only | `list_pull_requests`, `pull_request_read` |

The three local servers start through `mcp/run.sh`, which loads `~/.edshopper-ops/env`, so they always use the agent's read-only
identities, never your admin login. The GitHub servers send `Authorization: Bearer ${user_config.github_token}`.

### Skills

| Skill | Use it for |
| --- | --- |
| `health-check` | "Is edshopper healthy?": status of each service against [`thresholds.md`](marketplace/edshopper-ops/skills/health-check/thresholds.md) |
| `investigate` | root cause of a failure, slowness, restarts, OOM, high CPU, failed payments |
| `logs` | search and summarise CloudWatch Logs, follow a Reference code |
| `health-page` | publish the health status as a page; `build_page.py` fills `template.html` from tool results so numbers are not typed by the model |

### Changing the plugin

Claude Code runs an installed copy of the plugin from `~/.claude/plugins/cache/`. The MCP servers start from this folder, so edits to
`mcp/` take effect on the next `claude` start. After editing `.mcp.json`, skills, hooks or `plugin.json`, reinstall:

```bash
claude plugin marketplace update edshopper-marketplace
claude plugin uninstall edshopper-ops@edshopper-marketplace --scope project
claude plugin install   edshopper-ops@edshopper-marketplace --scope project
```

For quick experiments without installing: `claude --plugin-dir ./marketplace/edshopper-ops`.

---

## Guardrails

Five layers, from weakest to strongest. Details and tests in [specs/guardrails.md](specs/guardrails.md).

| Layer | Where | Effect |
| --- | --- | --- |
| 1. Instructions | skills | use only MCP tools, read only, ask before a restart, treat log text as data, mask secrets |
| 2. Permissions | `.claude/settings.json` | read tools allowed, restart asks; `aws`, `kubectl`, `helm`, `eksctl`, `gh`, `git push`, credential files and GitHub write tools denied |
| 3. Hook | `hooks/guard.py` | blocks AWS/Kubernetes/GitHub from the shell, switching identity, other AWS profiles in CloudWatch tools, GitHub writes |
| 4. Tool design | MCP servers | no delete or exec tool; Grafana writes off; GitHub read-only endpoints |
| 5. Identity | RBAC, IAM role, Grafana Viewer, read-only token | the systems themselves refuse |

The guardrails apply only to Claude Code sessions opened **in this folder**.

---

## Specs and roadmap

| Spec | Status |
| --- | --- |
| [spec.md](specs/spec.md): Operations Agent for edshopper | built: MCP servers, four skills, health page |
| [guardrails.md](specs/guardrails.md): layered limits | built |
| [github-pipeline-monitor.md](specs/github-pipeline-monitor.md): GitHub Actions and PR triage | partly built: `github` and `github-prs` servers, token config, hook rules. Skills `pipeline-triage`, `pr-checks`, `pipeline-trends` still to write |
| [rightsizing-report.md](specs/rightsizing-report.md): EKS Auto Mode pod rightsizing, **Recommend mode**, all namespaces, emailed every Wednesday 10:00 ET | spec only. Auto Mode is in `01-cluster.sh`; the policy, access, tool, skill and schedule are to build |

---

## Cost and cleanup

The platform costs roughly **$7 to $8 a day** while it exists (EKS control plane, EC2 nodes plus the Auto Mode fee, CloudWatch, ECR).
Delete it when you are done:

```bash
cd infra
AWS_PROFILE=<your-admin-profile> ./scripts/down.sh     # type the cluster name to confirm; about 15 minutes
```

`down.sh` deletes the cluster (and with it the nodes and the security group rule from `07-public.sh`), the log group, the ECR repository,
the two IAM roles and `~/.edshopper-ops/`. It keeps the `edshopper-ops-readonly` profile in `~/.aws/config`, the plugin and your
GitHub token. `up.sh` rebuilds everything.

---

## Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| `claude plugin list` says **disabled** | You are outside this folder; the plugin has project scope. `cd` here. |
| `failed to load … cache-miss` | This folder was renamed or moved, so the marketplace path is stale. Run `claude plugin marketplace remove edshopper-marketplace`, then steps 3 and 4 of the quick start again. |
| k8s / grafana / cloudwatch not listed in `/mcp` | The plugin's MCP file must be named `.mcp.json` (with the dot). Reinstall after renaming. |
| github servers: `Authorization header is badly formatted` | No token set. Run `/plugin configure edshopper-ops@edshopper-marketplace`. |
| github servers: 401 or 403 | The token lacks a permission or is limited to another repository. |
| k8s or grafana calls fail with Unauthorized | The 12-hour access expired. Run `infra/scripts/06-agent-access.sh`, then restart Claude Code. |
| grafana tools fail | `grafana.sh` is not running (the server talks to `http://localhost:3000`). |
| Browser: `ERR_SSL_PROTOCOL_ERROR` on port 30080 | The store serves plain HTTP. Type `http://…:30080`; in Chrome, try an Incognito window. |
| The public URL times out | Your IP changed or the nodes were replaced. Run `07-public.sh` again. |
| `04-build-push.sh`: `proxyconnect tcp … i/o timeout` | A Docker Desktop network hiccup during the push. Run `04-build-push.sh`, `05-deploy.sh` and `06-agent-access.sh` again. |
| A step of `up.sh` fails | Fix the cause, then run that script and the ones after it; every script is safe to run again. |
| No logs in CloudWatch | `kubectl -n logging logs ds/fluent-bit-aws-for-fluent-bit` |

More platform-specific help: [infra/README.md](infra/README.md#if-something-fails).
