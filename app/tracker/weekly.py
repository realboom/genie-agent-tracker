"""The weekly Genie Agent update, generated straight from the tracker tables.

Sections: portfolio summary, recently live, implementation in progress, ready to
implement, key risks, and decisions needed.
"""
from datetime import date, timedelta
from html import escape

from tracker import service

SUMMARY_ROWS = [("Deferred Demands", "Deferred"), ("New Demands", "New Demand"),
                ("Ready to Implement", "Ready to Implement"), ("Implementation", "Implementation"),
                ("Pilot", "Pilot"), ("In Production", "In Production")]
IN_FLIGHT = ("Implementation", "Pilot")


def join_names(names):
    names = list(names)
    if len(names) <= 1:
        return "".join(names)
    if len(names) == 2:
        return f"{names[0]} and {names[1]}"
    return ", ".join(names[:-1]) + f", and {names[-1]}"


def _fmt(d):
    return d.strftime("%B %-d, %Y") if d else ""


def build_weekly_update(repo, today=None, recent_days=120):
    today = today or date.today()
    agents = service.list_agents(repo, today=today, include_steps=True)
    defs = {s["step_id"]: s for s in repo.list_step_defs()}
    gate_names = {s["step_name"] for s in defs.values() if s["is_coe_gate"]}

    counts = {status: 0 for _, status in SUMMARY_ROWS}
    for a in agents:
        counts[a["portfolio_status"]] = counts.get(a["portfolio_status"], 0) + 1
    summary = [(label, counts[status]) for label, status in SUMMARY_ROWS] + [("Total", len(agents))]

    recently_live = sorted(
        (a for a in agents if a["portfolio_status"] == "In Production" and a.get("go_live_date")
         and a["go_live_date"] >= today - timedelta(days=recent_days)),
        key=lambda a: a["go_live_date"], reverse=True)

    in_progress = []
    for a in agents:
        if a["portfolio_status"] not in IN_FLIGHT or not a["progress"]:
            continue
        steps = sorted(a["steps"], key=lambda s: defs[s["step_id"]]["step_order"])
        a = dict(a)
        a["completed_step_names"] = [defs[s["step_id"]]["step_name"] for s in steps if s["status"] == "Complete"]
        in_progress.append(a)
    in_progress.sort(key=lambda a: (-a["progress"]["percent_complete"], a["agent_name"]))

    ready = sorted((a for a in agents if a["portfolio_status"] == "Ready to Implement"),
                   key=lambda a: a["created_at"])

    risks, decisions = [], []
    for a in sorted(in_progress, key=lambda a: (-len(a["progress"]["overdue_step_names"]), a["agent_name"])):
        overdue = a["progress"]["overdue_step_names"]
        if not overdue:
            continue
        noun = "story" if len(overdue) == 1 else "stories"
        risks.append(f"{a['agent_name']} has {len(overdue)} overdue {noun}: {join_names(overdue)}.")
        if gate_names & set(overdue):
            decisions.append(f"COE review clearance is needed for {a['agent_name']} before the next pilot milestone can move forward.")
        else:
            decisions.append(f"Confirm whether {a['agent_name']} should keep its current target date or be re-baselined.")

    return {"week_of": _fmt(today), "summary": summary, "recently_live": recently_live,
            "in_progress": in_progress, "ready_to_implement": ready, "key_risks": risks, "decisions": decisions}


_HEALTH_COLOR = {"On Track": "#00A972", "At Risk": "#B57A00", "Delayed": "#C41E1E"}


def render_html(u, app_url=""):
    """Email-friendly HTML (inline styles only) so it can be pasted into Outlook."""
    e = escape
    base = app_url.rstrip("/")
    link = lambda a: f'<a href="{e(base)}/agents/{e(a["request_id"])}">Open in tracker</a>' if base else ""
    td = 'style="border:1px solid #DCE0E2;padding:4px 8px;"'
    out = ['<div style="font-family:Segoe UI,Arial,sans-serif;font-size:14px;color:#0B2026;">',
           f'<h2 style="margin:0 0 4px 0;">Weekly Genie Agent Update: Week of {e(u["week_of"])}</h2>',
           '<p style="margin:0 0 12px 0;color:#5A6F77;">Generated from the Genie Agent Tracker.</p>',
           '<h3>Portfolio Summary</h3><table style="border-collapse:collapse;">',
           f'<tr><th {td}>Status</th><th {td}>Count</th></tr>']
    for label, n in u["summary"]:
        b = "font-weight:bold;" if label == "Total" else ""
        out.append(f'<tr><td {td}><span style="{b}">{e(label)}</span></td><td {td}><span style="{b}">{n}</span></td></tr>')
    out.append("</table>")

    out.append("<h3>Recently Live</h3>")
    if not u["recently_live"]:
        out.append("<p>No agents went live recently.</p>")
    for a in u["recently_live"]:
        out.append(f'<p><b>{e(a["agent_name"])}</b><br>Went live {e(_fmt(a["go_live_date"]))}<br>'
                   f'PM: {e(a.get("pm_name") or "TBD")} · Executive Sponsor: {e(a.get("executive_sponsor") or "TBD")} · '
                   f'Business Owner: {e(a.get("business_owner_name") or "TBD")}<br>{link(a)}</p>')

    out.append("<h3>Implementation In Progress</h3>")
    if not u["in_progress"]:
        out.append("<p>No agents in implementation or pilot.</p>")
    for a in u["in_progress"]:
        p = a["progress"]
        color = _HEALTH_COLOR.get(p["health"], "#0B2026")
        done = join_names(a["completed_step_names"]) or "None yet"
        current = p["current_step_name"] or "All steps complete"
        attn = (f'Attention needed: overdue items include {e(join_names(p["overdue_step_names"]))}.'
                if p["overdue_step_names"] else "No overdue stories are currently open.")
        out.append(
            f'<p><b>{e(a["agent_name"])}</b><br>Current step: {e(current)}<br>'
            f'Target date: {e(_fmt(a.get("target_date")) or "Not set")}<br>'
            f'<span style="color:{color};font-weight:bold;">{e(p["health"])}</span> · {p["percent_complete"]}% complete<br>'
            f'PM: {e(a.get("pm_name") or "TBD")} · COE Advisor: {e(a.get("coe_advisor_name") or "Unassigned")} · '
            f'Executive Sponsor: {e(a.get("executive_sponsor") or "TBD")}<br>'
            f'Completed steps: {e(done)}. Current focus: {e(current)}'
            f'{" (" + e(p["current_step_status"]) + ")" if p["current_step_status"] else ""}. {attn}<br>{link(a)}</p>')

    out.append("<h3>Ready to Implement</h3>")
    if not u["ready_to_implement"]:
        out.append("<p>None.</p>")
    else:
        out.append(f'<table style="border-collapse:collapse;"><tr><th {td}>Agent</th><th {td}>Request #</th>'
                   f'<th {td}>Champion</th><th {td}>PM</th><th {td}>Executive Sponsor</th><th {td}>Opened</th></tr>')
        for a in u["ready_to_implement"]:
            opened = a["created_at"].date() if hasattr(a["created_at"], "date") else a["created_at"]
            out.append(f'<tr><td {td}>{e(a["agent_name"])}</td><td {td}>{e(a["request_id"])}</td>'
                       f'<td {td}>{e(a.get("champion") or "")}</td><td {td}>{e(a.get("pm_name") or "")}</td>'
                       f'<td {td}>{e(a.get("executive_sponsor") or "")}</td><td {td}>{e(_fmt(opened))}</td></tr>')
        out.append("</table>")

    for title, items in (("Key Risks", u["key_risks"]), ("Upcoming Decisions Needed", u["decisions"])):
        out.append(f"<h3>{title}</h3>")
        out.append("<ul>" + "".join(f"<li>{e(i)}</li>" for i in items) + "</ul>" if items else "<p>None this week.</p>")
    out.append("</div>")
    return "\n".join(out)
