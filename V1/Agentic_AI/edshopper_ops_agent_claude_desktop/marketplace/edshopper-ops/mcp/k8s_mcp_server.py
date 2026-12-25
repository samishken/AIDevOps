"""MCP server for edshopper's Kubernetes namespace. It reads pods, deployments, logs and events, and can restart a deployment.

It uses the KUBECONFIG of the agent (a service account that can only see this namespace).
Claude Code starts it over stdio (see ../.mcp.json).
"""
import datetime as dt
import os

from kubernetes import client, config
from mcp.server.mcpserver import MCPServer
from mcp_types import ToolAnnotations

NAMESPACE = os.getenv("SHOP_NAMESPACE", "edshopper")
config.load_kube_config()
core = client.CoreV1Api()
apps = client.AppsV1Api()
mcp = MCPServer("edshopper-k8s")


@mcp.tool()
def list_deployments() -> dict:
    """edshopper's deployments with ready and desired replicas and the image."""
    return {"deployments": [
        {"name": d.metadata.name, "ready": d.status.ready_replicas or 0, "desired": d.spec.replicas,
         "image": d.spec.template.spec.containers[0].image}
        for d in apps.list_namespaced_deployment(NAMESPACE).items]}


@mcp.tool()
def list_pods() -> dict:
    """edshopper's pods: phase, ready, restarts, why a container is waiting (CrashLoopBackOff, ImagePullBackOff),
    why it last stopped (OOMKilled, Error) and its CPU and memory limits."""
    pods = []
    for pod in core.list_namespaced_pod(NAMESPACE).items:
        status = (pod.status.container_statuses or [None])[0]
        waiting = status.state.waiting if status else None
        last = status.last_state.terminated if status else None
        limits = pod.spec.containers[0].resources.limits or {}
        pods.append({
            "name": pod.metadata.name, "app": (pod.metadata.labels or {}).get("app"), "phase": pod.status.phase,
            "ready": bool(status and status.ready), "restarts": status.restart_count if status else 0,
            "waiting_reason": waiting.reason if waiting else None,
            "last_stop_reason": last.reason if last else None,
            "last_stop_at": last.finished_at.isoformat() if last and last.finished_at else None,
            "cpu_limit": limits.get("cpu"), "memory_limit": limits.get("memory"),
        })
    return {"now": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "pods": pods}


@mcp.tool()
def get_pod_logs(pod_name: str, lines: int = 50, previous: bool = False) -> str:
    """The last log lines of a pod. previous=True gives the logs of the container before the last restart."""
    logs = core.read_namespaced_pod_log(pod_name, NAMESPACE, tail_lines=lines, previous=previous)
    return logs or "(no logs)"


@mcp.tool()
def get_events() -> dict:
    """Recent events of edshopper (image pulls, probe failures, back-off restarts, scheduling)."""
    events = sorted(core.list_namespaced_event(NAMESPACE).items, key=lambda e: e.metadata.creation_timestamp)[-30:]
    return {"events": [{"type": e.type, "reason": e.reason, "object": e.involved_object.name, "message": e.message,
                        "count": e.count} for e in events]}


@mcp.tool(annotations=ToolAnnotations(destructiveHint=True))
def restart_deployment(deployment_name: str) -> str:
    """Rollout restart of one deployment. This changes the cluster: only after the user approved it."""
    now = dt.datetime.now(dt.timezone.utc).isoformat()
    patch = {"spec": {"template": {"metadata": {"annotations": {"kubectl.kubernetes.io/restartedAt": now}}}}}
    apps.patch_namespaced_deployment(deployment_name, NAMESPACE, patch)
    return f"Restart of {deployment_name} started."


if __name__ == "__main__":
    mcp.run()