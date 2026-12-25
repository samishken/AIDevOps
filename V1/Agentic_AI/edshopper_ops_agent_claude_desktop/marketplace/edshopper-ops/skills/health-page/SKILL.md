---
name: health-page
description: Publish the health of the edshopper app as a web page (a Claude Artifact). Use when the user asks for a dashboard, a report page, an artifact, a health report to share, or to refresh the health page.
allowed-tools: Bash(python3 "${CLAUDE_SKILL_DIR}/build_page.py" *)
---

# Health page

The page is a **snapshot**: it shows edshopper at the time the data was collected. Rebuilding it adds one check to its history strip.

## Steps

1. Read `queries.md` in this skill's folder, and `../health-check/thresholds.md`.
2. Collect the data with the MCP tools listed in `queries.md`. Judge the status with the thresholds.
3. Write `reports/data.json` in the project. Put each tool result in as the tool returned it; do not convert, round or add up anything.
4. Build the page:

   ```bash
   python3 "${CLAUDE_SKILL_DIR}/build_page.py" reports/data.json reports/health.html
   ```

5. Publish `reports/health.html` as a private Artifact.
   - If `reports/artifact-url.txt` exists, **update that Artifact** (read it first, then publish to that address), so bookmarks keep working.
   - Otherwise publish a new one and write its address into `reports/artifact-url.txt`.
   - If publishing is not available, tell the user to open `reports/health.html` in a browser.
6. Answer with the status in one line, the problems, and the page address.

## Rules

- Only real results from the tools. If a source failed, leave its key out, add its name to `missing`, and say so.
- No tokens, account IDs, ARNs or full log dumps. Mask email addresses and card-like numbers in `evidence`.
- Do not edit `build_page.py` or `template.html`, and do not write HTML yourself.
- Use only this plugin's MCP tools. Never use the shell to reach AWS or Kubernetes.