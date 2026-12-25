# What "unhealthy" means for edshopper

Namespace: `edshopper`. Log group: `/edshopper/app`. Services: web, catalog, cart, payment (traffic only generates load).

| Rule | Unhealthy when |
| --- | --- |
| Replicas | ready is less than desired |
| Waiting | CrashLoopBackOff, ImagePullBackOff or ErrImagePull |
| OOM | last stop reason OOMKilled in the last hour |
| Restarts | 3 or more restarts in the last hour |
| CPU | above 80% of the limit for the last 5 minutes |
| Memory | above 80% of the limit |
| Errors | more than 5 ERROR log lines in 15 minutes |
| HTTP | more than 5% of requests answered with 5xx over 5 minutes |

Overall: **down** if any service has 0 ready pods; **degraded** if any rule fires; otherwise **healthy**.

## Prometheus queries

CPU, % of limit:

```text
100 * sum by (pod) (rate(container_cpu_usage_seconds_total{namespace="edshopper",container!="",container!="POD"}[5m])) / sum by (pod) (kube_pod_container_resource_limits{namespace="edshopper",resource="cpu"})
```

Memory, % of limit:

```text
100 * sum by (pod) (container_memory_working_set_bytes{namespace="edshopper",container!="",container!="POD"}) / sum by (pod) (kube_pod_container_resource_limits{namespace="edshopper",resource="memory"})
```

Restarts in the last hour:

```text
sum by (pod) (increase(kube_pod_container_status_restarts_total{namespace="edshopper"}[1h]))
```

5xx share of requests (the label `app` is the service):

```text
100 * (sum by (app) (rate(shop_requests_total{status=~"5.."}[5m])) or sum by (app) (rate(shop_requests_total[5m])) * 0) / sum by (app) (rate(shop_requests_total[5m]))
```

## CloudWatch Logs Insights query (log group `/edshopper/app`, last 15 minutes)

```text
filter data.level = "ERROR" | stats count(*) as errors by data.service, data.message | sort errors desc | limit 20
```