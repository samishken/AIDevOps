---
name: health-check
description: Check the health of the edshopper app and report it. Use when the user asks for a health check, a status report, "how is edshopper" or "how is the store", or what is unhealthy, using too much CPU or running out of memory.
---

# Health check of edshopper (read-only)

Read `thresholds.md` in this skill's folder first. It decides what counts as unhealthy.

## Tools

Use only this plugin's MCP tools (`k8s`, `grafana`, `cloudwatch`). Never use the shell, `aws`, `kubectl` or another MCP server for the same job.
If a tool is not available, say which one, report what you could not check, and do not work around it.
Do not pass `profile_name` to the CloudWatch tools.

## Steps

1. **Kubernetes:** `list_deployments`, then `list_pods`. Note every pod that is not ready, is waiting, restarted, or was OOMKilled.
2. **Events:** `get_events`. Keep the warnings.
3. **Metrics:** find the Prometheus data source with `list_datasources`, then run the queries in `thresholds.md` with `query_prometheus`.
4. **Logs:** count the ERROR lines by service for the last 15 minutes (query in `thresholds.md`).
5. For each problem, get one piece of evidence. Do not investigate further unless asked.

## Report

- First line: **healthy**, **degraded** or **down**, and why.
- A table of services: ready/desired, restarts, CPU % of limit, memory % of limit, errors.
- For each problem: the evidence (quote one event or log line) and the likely cause.
- At most three suggested actions. Say which of them change something, so a person can approve.
- If a source failed, name it. Never fill a gap with a guess.

Do not restart or change anything during a health check.