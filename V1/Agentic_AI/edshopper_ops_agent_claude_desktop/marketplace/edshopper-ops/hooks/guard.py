"""PreToolUse hook: Claude Code sends the tool call it wants to make; exit code 2 blocks it and tells Claude why.

Three jobs:
  1. Shell commands: AWS, Kubernetes and GitHub are reached only through the MCP servers, never from the shell.
  2. CloudWatch tools: they accept a profile name, so stop Claude from picking a different AWS login.
  3. GitHub tools: only read calls. Anything that triggers, re-runs, cancels, merges or writes is stopped.

This is a safety net, not a security boundary: a cleverly written command can get past a text match.
The real limits are the read-only Kubernetes, AWS and GitHub identities (the GitHub token has read scopes only).
"""
import json
import re
import sys

READONLY_PROFILE = "edshopper-ops-readonly"

SHELL_RULES = [
    (r"(^|[\s;&|(`'\"=]|bin/)(aws|kubectl|eksctl|helm)($|[\s;&|)`'\",])", "calling AWS or Kubernetes from the shell (use the MCP tools)"),
    (r"\bboto3\b|\b(import|from)\s+kubernetes\b", "calling AWS or Kubernetes from a script (use the MCP tools)"),
    (r"--kubeconfig|KUBECONFIG=|AWS_PROFILE=|--profile\b", "switching to another identity"),
    (r"\.edshopper-ops|\.kube/|\.aws/", "reading credential files"),
    (r"(^|[\s;&|(`'\"=]|bin/)gh($|[\s;&|)`'\",])", "calling GitHub with the gh command (use the GitHub MCP tools)"),
    (r"\bgit\s+(-\S+\s+)*push\b", "pushing to GitHub (a person does that)"),
    (r"api\.github\.com|\bGITHUB_TOKEN\b|\bGH_TOKEN\b|\bgithub_pat_|\bghp_", "calling the GitHub API or using a GitHub token from the shell"),
]

# Words in a GitHub tool name or its `method` argument that mean a change. The server is already read-only; this is a second lock.
GITHUB_WRITE = re.compile(r"(rerun|re_run|re-run|cancel|trigger|dispatch|delete|merge|create|update|write|approve|add_|remove_|force)", re.I)


def block(reason):
    print(f"Blocked by the edshopper-ops guardrail: {reason} is not allowed. "
          "If the MCP tools cannot do the job, say so and stop.", file=sys.stderr)
    sys.exit(2)


event = json.load(sys.stdin)
tool, arguments = event.get("tool_name", ""), event.get("tool_input", {})

if tool == "Bash":
    for pattern, reason in SHELL_RULES:
        if re.search(pattern, arguments.get("command", "")):
            block(reason)
elif tool.startswith("mcp__plugin_edshopper-ops_github"):
    name = tool.split("__")[-1]
    if GITHUB_WRITE.search(name) or GITHUB_WRITE.search(str(arguments.get("method", ""))):
        block("changing anything on GitHub (this agent only reads)")
elif arguments.get("profile_name") not in (None, "", READONLY_PROFILE):
    block("choosing another AWS profile")