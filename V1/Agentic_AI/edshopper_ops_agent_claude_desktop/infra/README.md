# edshopper platform

Builds **edshopper**, a small online store on Amazon EKS, with its logs and metrics.
The [Operations Agent](../edshopper_ops_agent/README.md) watches this platform.

```text
customers → edshopper (web, catalog, cart, payment) on EKS
                 ├─ logs    → Fluent Bit → CloudWatch Logs
                 ├─ metrics → Prometheus → Grafana
                 └─ state   → Kubernetes API
```

> These scripts create real AWS resources that **cost money while they exist**: roughly $7 to $8 a day by estimate.
> Delete them when you finish (see [Cleanup](#cleanup)).

## What you need

- macOS, Linux, or Windows with WSL 2 (see [On Windows](#on-windows))
- An AWS account with a default VPC, and the AWS CLI logged in with rights to create EKS clusters, IAM roles, ECR repositories and log groups
- `aws`, `eksctl`, `kubectl`, `helm`, `python3`
- Docker, **running** (check with `docker info`)

## On Windows

The scripts are `bash` scripts, so run them in **WSL 2**, which is Ubuntu inside Windows.
PowerShell and Command Prompt cannot run them, and Git Bash changes values such as `/edshopper/app` into Windows paths.

1. Open PowerShell **as administrator**, run the command below, restart the computer, then open **Ubuntu** and create your user. ([Microsoft's guide](https://learn.microsoft.com/windows/wsl/install))

   ```powershell
   wsl --install
   ```

2. Install Docker Desktop on Windows, then turn on **Settings → Resources → WSL integration** for Ubuntu. ([Docker's guide](https://docs.docker.com/desktop/features/wsl/))
3. **Inside Ubuntu**, install the Linux versions of the [AWS CLI](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html), [eksctl](https://eksctl.io/installation/), [kubectl](https://kubernetes.io/docs/tasks/tools/install-kubectl-linux/) and [Helm](https://helm.sh/docs/intro/install/). Tools installed on the Windows side do not count.
4. Log in to AWS **inside Ubuntu**, for example with `aws configure`. Ubuntu keeps its own AWS settings.
5. Get the project into your Ubuntu home folder (run `cd ~` first), **not** under `/mnt/c`. A copy made on the Windows side can have Windows line endings, which break the scripts.

Then follow the steps below in the Ubuntu terminal. `http://localhost:8080` and `http://localhost:3000` open in your Windows browser.

For the Operations Agent, [install Claude Code](https://code.claude.com/docs/en/setup) and `uv` inside Ubuntu too, and run the `claude` command there, because the agent's access is saved in your Ubuntu home folder.

## Set up (about 30 minutes)

Get the project:

```bash
git clone https://github.com/edueki/AIDevOps.git
```

```bash
cd AIDevOps/V1/Agentic_AI/infra
```

Check the values in `config.env`: the region and the Kubernetes version. Leave `NAMESPACE` and `LOG_GROUP` as they are, because some YAML files repeat them.

Then create everything:

```bash
./scripts/up.sh
```

`up.sh` runs these in order. You can also run them one at a time.

| Script | Does |
| --- | --- |
| `01-cluster.sh` | EKS cluster `edshopper-ops` in EKS Auto Mode (AWS manages the nodes), in your default VPC |
| `02-logging.sh` | log group `/edshopper/app` (kept 3 days), IAM role, Fluent Bit |
| `03-monitoring.sh` | Prometheus and Grafana |
| `04-build-push.sh` | builds the app image and pushes it to ECR |
| `05-deploy.sh` | the app and its traffic generator |
| `06-agent-access.sh` | the agent's own access: Kubernetes, AWS and Grafana |

### What `06-agent-access.sh` gives the agent

| Where | The agent can |
| --- | --- |
| Kubernetes | read pods, logs, events, services, deployments and replica sets in `edshopper`, and `patch` deployments (used to restart them) |
| AWS | read CloudWatch Logs under `/edshopper/` |
| Grafana | view (Viewer role) |

It also:

- writes the agent's settings and kubeconfig in `~/.edshopper-ops/`, replacing earlier ones
- adds a profile named `edshopper-ops-readonly` to `~/.aws/config`
- adds the read-only settings to `../edshopper_ops_agent/.claude/settings.local.json`

The access lasts **12 hours**. Run the script again when it expires.

## Run

In two terminals, from `infra`, and leave them open:

```bash
./scripts/shop.sh
```

```bash
./scripts/grafana.sh
```

edshopper is at http://localhost:8080 and Grafana at http://localhost:3000.
A traffic generator places orders all the time, so there are always logs and metrics. The activity is simulated, and no real money is taken.

Then set up the agent: [Operations Agent](../edshopper_ops_agent/README.md).

## Check that logs and metrics arrive

```bash
aws logs tail /edshopper/app --since 2m
```

If you changed the region, add `--region` with your region.

In Grafana, open **Explore** and run `sum by (app) (rate(shop_requests_total[5m]))`.

## Break the app

From `infra`:

```bash
./scripts/faults.sh payment-errors
```

| Fault | What happens |
| --- | --- |
| `payment-errors` | the card processor often stops answering, so many checkouts fail |
| `oom` | the cart leaks memory and is killed (OOMKilled) |
| `cpu` | the catalog uses all of its CPU |
| `bad-release` | a payment image that does not exist is deployed |
| `reset` | everything back to normal |

Wait 3 to 5 minutes after switching a fault on, then ask the agent. What a good answer contains is in the agent's [spec](../edshopper_ops_agent/specs/spec.md#acceptance-tests).

When a checkout fails, edshopper shows a **Reference** code. The same code is in the logs of every service that handled the request, so you can give it to the agent.

## If you change the app

After editing `app/`, raise `IMAGE_TAG` in `config.env`, run `scripts/04-build-push.sh` and `scripts/05-deploy.sh`, then start `shop.sh` again.

## Cleanup

From `infra`:

```bash
./scripts/down.sh
```

It asks you to type the cluster name, then deletes the cluster, the log group, the image repository, the two IAM roles and `~/.edshopper-ops/`.
The profile `edshopper-ops-readonly` stays in `~/.aws/config`; remove it if you like.

## If something fails

| What you see | What to check |
| --- | --- |
| "Docker is not running" | start Docker, then check `docker info` |
| "No default VPC" | run the command that the message shows |
| `$'\r': command not found` | the files have Windows line endings: get the project again inside Ubuntu, as in [On Windows](#on-windows) |
| A step of `up.sh` fails | fix the cause, then run that script and the ones after it |
| Kubernetes calls by the agent say Unauthorized | the access has expired: run `06-agent-access.sh`, then start a new Claude Code session |
| Grafana tools fail | `grafana.sh` is not running, or the access has expired |
| No logs in CloudWatch | `kubectl -n logging logs ds/fluent-bit-aws-for-fluent-bit` |
