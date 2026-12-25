"""Builds the health page from the tool results the agent collected.

    python3 build_page.py reports/data.json reports/health.html

data.json holds the results as the tools returned them (see SKILL.md). This script does the sums and the
time conversions, so the numbers on the page are not typed or calculated by hand.
A source that is left out is shown as "no data", never as zero.
"""
import base64
import datetime as dt
import json
import re
import sys
from pathlib import Path

SERVICES = ["web", "catalog", "cart", "payment"]          # traffic only generates load, so it is not shown
PAID, FAILED = "payment accepted", "checkout failed: payment was not accepted"


def epoch(value):
    """Epoch seconds (Grafana) or 'YYYY-MM-DD HH:MM:SS.000' in UTC (CloudWatch) to epoch seconds."""
    if isinstance(value, (int, float)):
        return value
    return dt.datetime.fromisoformat(str(value).replace("Z", "")).replace(tzinfo=dt.timezone.utc).timestamp()


def slots(minutes=30, width=120):
    """The start of every complete 2-minute slot. A slot with no log lines is a real zero, not a gap.
    The oldest and newest slots are only partly inside the 30 minutes, so they are left out."""
    end = int(dt.datetime.now().timestamp()) // width * width          # now, rounded down
    return list(range(end - minutes * 60 + width, end, width))


def clock(value):
    return dt.datetime.fromtimestamp(epoch(value)).strftime("%H:%M")


def series(result):
    """Grafana range query result -> [{name, points: [[HH:MM, value]]}]."""
    lines = []
    for item in result or []:
        name = item["metric"].get("service") or item["metric"].get("app")
        if name in SERVICES:
            points = [[clock(t), round(float(v), 1)] for t, v in item["values"] if str(v) != "NaN"]
            lines.append({"name": name, "points": points})
    return sorted(lines, key=lambda line: SERVICES.index(line["name"]))


def latest(lines, name):
    found = [line["points"][-1][1] for line in lines if line["name"] == name and line["points"]]
    return found[0] if found else None


def build(raw, previous_history):
    charts = {key: series(raw.get(key)) for key in ("requests", "errors_5xx", "cpu", "memory")}

    top_errors = None
    if "top_errors" in raw:
        top_errors = [{"service": row["data.service"], "message": row["data.message"], "count": int(row["errors"])}
                      for row in raw["top_errors"]]

    pods = [p for p in raw.get("pods", []) if p.get("app") in SERVICES]
    services = []
    for deployment in raw.get("deployments", []):
        name = deployment["name"]
        if name not in SERVICES:
            continue
        services.append({
            "name": name, "ready": deployment["ready"], "desired": deployment["desired"],
            "restarts": sum(p["restarts"] for p in pods if p["app"] == name) if pods else None,
            "cpu_pct": latest(charts["cpu"], name), "memory_pct": latest(charts["memory"], name),
            "requests_per_s": latest(charts["requests"], name), "error_5xx_pct": latest(charts["errors_5xx"], name),
            "errors": None if top_errors is None else sum(e["count"] for e in top_errors if e["service"] == name),
        })
    services.sort(key=lambda s: SERVICES.index(s["name"]))

    checkouts = None
    if "checkouts_over_time" in raw:
        bins = {start: [0, 0] for start in slots()}
        for row in raw["checkouts_over_time"]:
            if epoch(row["t"]) in bins:
                bins[epoch(row["t"])][0 if row["data.message"] == PAID else 1] += int(row["n"])
        checkouts = [[clock(t), *bins[t]] for t in bins]

    orders = revenue = failed = success = None
    if "checkout_totals" in raw:
        totals = {row["data.message"]: row for row in raw["checkout_totals"]}
        orders = int(totals.get(PAID, {}).get("n", 0))
        revenue = round(float(totals.get(PAID, {}).get("amount", 0)))
        failed = int(totals.get(FAILED, {}).get("n", 0))
        success = round(100 * orders / (orders + failed), 1) if orders + failed else None

    requests_total = None
    if charts["requests"]:
        # web is where customer requests enter the app
        requests_total = latest(charts["requests"], "web")

    errors_time = None
    if "errors_over_time" in raw:
        found = {epoch(row["t"]): int(row["n"]) for row in raw["errors_over_time"]}
        errors_time = [[clock(t), found.get(t, 0)] for t in slots()]

    kpis = {
        "services_ok": sum(1 for s in services if s["ready"] >= s["desired"] and s["ready"] > 0) if services else None,
        "services_total": len(services) or None,
        "pods_ready": sum(s["ready"] for s in services) if services else None,
        "pods_total": sum(s["desired"] for s in services) if services else None,
        "web_requests_per_s": requests_total,
        "orders": orders, "revenue": revenue, "failed_payments": failed, "success_pct": success,
        "error_lines": None if top_errors is None else sum(e["count"] for e in top_errors),
        "restarts": sum(p["restarts"] for p in pods) if pods else None,
    }

    now = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    return {
        "generated_at": now,
        "status": raw.get("status", "unknown"),
        "summary": raw.get("summary", ""),
        "missing": raw.get("missing", []),
        "kpis": kpis,
        "services": services,
        "problems": raw.get("problems", []),
        "charts": charts,
        "checkouts": checkouts,
        "errors_time": errors_time,
        "top_errors": top_errors,
        "events": [e for e in raw.get("events", []) if e.get("type") == "Warning"] if "events" in raw else None,
        "pods": pods,
        "history": (previous_history + [{"at": now, "status": raw.get("status", "unknown")}])[-30:],
    }


DATA_BLOCK = re.compile(r'(<script type="application/json" id="data">)(.*?)(</script>)', re.S)

if __name__ == "__main__":
    source, target = Path(sys.argv[1]), Path(sys.argv[2])
    raw = json.loads(source.read_text())
    missing_keys = [key for key in ("status", "summary", "problems") if key not in raw]
    if missing_keys:
        sys.exit(f"data.json needs these keys: {', '.join(missing_keys)}")

    history = []                                       # earlier checks, taken from the page being replaced
    if target.exists():
        block = DATA_BLOCK.search(target.read_text())
        if block:
            history = json.loads(block.group(2)).get("history", [])

    data = json.dumps(build(raw, history)).replace("<", "\\u003c")      # log text must never become HTML
    template = Path(__file__).with_name("template.html").read_text()
    target.parent.mkdir(parents=True, exist_ok=True)
    logo = base64.b64encode(Path(__file__).with_name("logo.png").read_bytes()).decode()
    template = template.replace("LOGO_DATA", "data:image/png;base64," + logo)
    target.write_text(DATA_BLOCK.sub(lambda m: m.group(1) + data + m.group(3), template, count=1))
    print(f"Built {target}: status {raw['status']}, {len(history) + 1} check(s) in the history")