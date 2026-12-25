# What goes into `reports/data.json`

```json
{
  "status": "healthy | degraded | down",
  "summary": "one or two sentences",
  "problems": [{"service": "payment", "title": "short", "severity": "bad | warn", "evidence": "one quoted line", "action": "next step"}],
  "missing": [],
  "deployments": [], "pods": [], "events": [],
  "cpu": [], "memory": [], "requests": [], "errors_5xx": [],
  "checkout_totals": [], "checkouts_over_time": [], "errors_over_time": [], "top_errors": []
}
```

`problems` is `[]` when nothing is wrong. An empty result stays `[]`: it means "nothing found", which is different from a missing key.

## Kubernetes

| Key | Tool | Put in |
| --- | --- | --- |
| `deployments` | `list_deployments` | the `deployments` list |
| `pods` | `list_pods` | the `pods` list |
| `events` | `get_events` | the `events` list |

## Prometheus (`query_prometheus`)

`queryType` range, from `now-30m` to `now`, `stepSeconds` 120. Put the result's `data` list under the key.

`cpu`

```text
100 * max by (service) (label_replace(sum by (pod) (rate(container_cpu_usage_seconds_total{namespace="edshopper",container!="",container!="POD"}[5m])) / sum by (pod) (kube_pod_container_resource_limits{namespace="edshopper",resource="cpu"}), "service", "$1", "pod", "(.+)-[a-z0-9]+-[a-z0-9]+"))
```

`memory`

```text
100 * max by (service) (label_replace(sum by (pod) (container_memory_working_set_bytes{namespace="edshopper",container!="",container!="POD"}) / sum by (pod) (kube_pod_container_resource_limits{namespace="edshopper",resource="memory"}), "service", "$1", "pod", "(.+)-[a-z0-9]+-[a-z0-9]+"))
```

`requests`

```text
sum by (app) (rate(shop_requests_total[2m]))
```

`errors_5xx`

```text
100 * (sum by (app) (rate(shop_requests_total{status=~"5.."}[5m])) or sum by (app) (rate(shop_requests_total[5m])) * 0) / sum by (app) (rate(shop_requests_total[5m]))
```

## CloudWatch Logs (`execute_log_insights_query`, log group `/edshopper/app`)

Put the result's `results` list under the key.

`checkout_totals`, last **15** minutes

```text
filter data.message in ["payment accepted", "checkout failed: payment was not accepted"] | stats count(*) as n, sum(data.amount) as amount by data.message
```

`checkouts_over_time`, last **30** minutes

```text
filter data.message in ["payment accepted", "checkout failed: payment was not accepted"] | stats count(*) as n by bin(2m) as t, data.message | sort t asc
```

`errors_over_time`, last **30** minutes

```text
filter data.level = "ERROR" | stats count(*) as n by bin(2m) as t | sort t asc
```

`top_errors`, last **15** minutes

```text
filter data.level = "ERROR" | stats count(*) as errors by data.service, data.message | sort errors desc | limit 20
```