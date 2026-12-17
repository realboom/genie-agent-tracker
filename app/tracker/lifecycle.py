"""Genie Agent lifecycle: the tracked steps every agent moves through, and the
rules that turn step rows into progress, current step, and health.

The default steps are a typical Genie COE lifecycle (one tracked story per
step). Health: 0 overdue steps = On Track, 1 = At Risk, 2 or more = Delayed.
"""
from datetime import date, datetime

STEP_STATUSES = ["Draft", "Ready", "Work in Progress", "Complete"]

PORTFOLIO_STATUSES = [
    "New Demand",
    "Ready to Implement",
    "Implementation",
    "Pilot",
    "In Production",
    "Deferred",
]

DEFAULT_STEPS = [
    {"step_id": 1, "step_key": "pre_training", "step_name": "Complete Pre-Training Material",
     "description": "Team watches the pre-recorded videos and reviews the handouts.", "is_coe_gate": False},
    {"step_id": 2, "step_key": "schedule_training", "step_name": "Schedule Training",
     "description": "Team is booked into a live build session.", "is_coe_gate": False},
    {"step_id": 3, "step_key": "discovery_prototype", "step_name": "Complete Discovery App & Develop Prototype Genie Agent",
     "description": "Discovery with business users and SMEs; dev metric view and dev Genie Agent created.", "is_coe_gate": False},
    {"step_id": 4, "step_key": "gold_metric_views", "step_name": "Build / Finalize Gold Data Sources / Metric Views",
     "description": "Gold-layer sources finalized with the data architect; metric view promoted after architect approval.", "is_coe_gate": False},
    {"step_id": 5, "step_key": "initial_coe_review", "step_name": "Initial COE Review (Prototype Readiness)",
     "description": "COE review board confirms the prototype is ready for pilot.", "is_coe_gate": True},
    {"step_id": 6, "step_key": "access_security", "step_name": "Genie Agent Access & Security Provisioning",
     "description": "Allowed groups set; PHI masking and row-level security verified.", "is_coe_gate": False},
    {"step_id": 7, "step_key": "pilot_1", "step_name": "Pilot Genie Agent Phase 1",
     "description": "4 to 6 testers ask questions and give feedback in weekly touchpoints.", "is_coe_gate": False},
    {"step_id": 8, "step_key": "pilot_2", "step_name": "Pilot Genie Agent Phase 2",
     "description": "Larger group soft go-live for about two weeks; verify access, function, and stability.", "is_coe_gate": False},
    {"step_id": 9, "step_key": "go_live", "step_name": "Go Live",
     "description": "Production agent live: user access provisioned, usage guidance shared, support path defined.", "is_coe_gate": True},
]
for _i, _s in enumerate(DEFAULT_STEPS, start=1):
    _s["step_order"] = _i

_STEP_BY_ID = {s["step_id"]: s for s in DEFAULT_STEPS}

# What the COE review board confirms before approving each gate.
GATE_CHECKLISTS = {
    "initial_coe_review": [
        "Business context, key terms, and question bank captured in the Discovery App with the business owner",
        "Metric view sources only from approved gold-layer tables",
        "Dev metric view and dev Genie Agent created and clearly named as development",
        "Metric view owners, QA user, steward group, and allowed groups set",
        "Benchmark, testing, out-of-scope, and clarifying questions tested in chat mode and agent mode",
        "Scope guardrails defined: what the agent must not answer or guess",
    ],
    "go_live": [
        "Pilot feedback triaged with no open severe issues",
        "Benchmarks rerun and passing at the agreed accuracy",
        "PHI masking and row-level security verified with test identities",
        "Production Genie Agent created on the production metric view",
        "User access provisioned through groups",
        "Usage guidance shared and a support path defined for user questions",
    ],
}

REVIEW_DECISIONS = ["Approved", "Changes Requested"]


def health_for_overdue(overdue_count, at_risk=1, delayed=2):
    if overdue_count >= delayed:
        return "Delayed"
    if overdue_count >= at_risk:
        return "At Risk"
    return "On Track"


def _as_date(value):
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def compute_progress(step_rows, today=None, step_defs=None):
    """Summarize an agent's step rows.

    step_rows: dicts with step_id, status, due_date (date, ISO string, or None).
    Returns current step, completion counts, overdue steps, and health.
    """
    today = today or date.today()
    defs = {s["step_id"]: s for s in (step_defs or DEFAULT_STEPS)}
    rows = sorted(step_rows, key=lambda r: defs[r["step_id"]]["step_order"])

    completed = [r for r in rows if r["status"] == "Complete"]
    incomplete = [r for r in rows if r["status"] != "Complete"]
    overdue = [r for r in incomplete
               if _as_date(r.get("due_date")) is not None and _as_date(r["due_date"]) < today]
    current = incomplete[0] if incomplete else None
    total = len(rows)

    return {
        "total_steps": total,
        "completed_steps": len(completed),
        "percent_complete": round(len(completed) / total * 100) if total else 0,
        "current_step_id": current["step_id"] if current else None,
        "current_step_name": defs[current["step_id"]]["step_name"] if current else None,
        "current_step_status": current["status"] if current else None,
        "overdue_step_names": [defs[r["step_id"]]["step_name"] for r in overdue],
        "health": health_for_overdue(len(overdue)),
    }
