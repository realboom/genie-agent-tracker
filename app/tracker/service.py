"""Business rules: who can do what, and what each action changes.

Roles: "coe" (member of the Genie COE review group) or "member" (everyone
else). Everyone can view the whole portfolio and submit requests. A member can
edit a request if they submitted it or are its PM, COE advisor, or business
owner. Only the COE:
  - triages requests and changes portfolio status (deferring needs a reason)
  - assigns the COE advisor
  - decides gate reviews (gate steps complete only through an approved review)
  - re-baselines the target date once Implementation has started
  - edits the glossary and lifecycle step wording
"""
import json
import uuid
from datetime import date, datetime, timedelta, timezone

from tracker.intake import validate_intake
from tracker.lifecycle import (GATE_CHECKLISTS, PORTFOLIO_STATUSES, REVIEW_DECISIONS, STEP_STATUSES,
                               compute_progress)

COE_ONLY_FIELDS = {"coe_advisor_name", "coe_advisor_email"}
STEP_FIELDS = {"status", "owner", "due_date", "notes"}
LOCKED_TARGET_STATUSES = {"Implementation", "Pilot", "In Production"}
GLOSSARY_EDIT_FIELDS = {"term", "definition", "details"}
STEP_DEF_EDIT_FIELDS = {"step_name", "description"}


class Forbidden(Exception):
    pass


class Conflict(Exception):
    pass


class ValidationFailed(Exception):
    def __init__(self, errors):
        super().__init__("; ".join(f"{k}: {v}" for k, v in errors.items()))
        self.errors = errors


def _now():
    # millisecond precision so the value round-trips exactly through Postgres and JSON
    n = datetime.now(timezone.utc).replace(tzinfo=None)
    return n.replace(microsecond=(n.microsecond // 1000) * 1000)


def _bump(previous):
    """A new edit timestamp strictly later than the previous one, so two edits in
    the same millisecond still produce different versions."""
    n = _now()
    if previous is not None:
        prev = previous if isinstance(previous, datetime) else datetime.fromisoformat(str(previous))
        if n <= prev:
            n = prev + timedelta(milliseconds=1)
    return n


def _norm(email):
    return (email or "").strip().lower()


def can_edit(agent, user, role):
    if role == "coe":
        return True
    owners = {_norm(agent.get(k)) for k in ("created_by", "pm_email", "coe_advisor_email", "business_owner_email")}
    return _norm(user) in owners - {""}


def _log(repo, rid, user, action, details):
    repo.insert_activity({"event_id": str(uuid.uuid4()), "request_id": rid, "event_ts": _now(),
                          "actor": user, "action": action, "details": json.dumps(details, default=str)})


def _parse_date(value, field):
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        raise ValidationFailed({field: "Use a date like 2026-11-30."})


def _coerce(payload):
    out = dict(payload)
    for k in ("users_at_rollout", "users_at_scale"):
        if out.get(k) not in (None, ""):
            out[k] = int(out[k])
        elif k in out:
            out[k] = None
    if "requested_timeline" in out:
        out["requested_timeline"] = _parse_date(out["requested_timeline"], "requested_timeline")
    return out


def _with_progress(repo, agent, today, step_defs=None, steps=None):
    step_defs = step_defs or repo.list_step_defs()
    steps = repo.list_steps(agent["request_id"]) if steps is None else steps
    agent = dict(agent)
    agent["progress"] = compute_progress(steps, today=today, step_defs=step_defs) if steps else None
    return agent


def submit_request(repo, payload, user, today=None, min_questions=10):
    errors = validate_intake(payload, min_questions=min_questions)
    if errors:
        raise ValidationFailed(errors)
    now = _now()
    rid = repo.next_request_id()
    row = _coerce(payload)
    row.update({"request_id": rid, "portfolio_status": "New Demand", "target_date": None, "go_live_date": None,
                "status_note": None, "created_by": user, "created_at": now, "updated_by": user, "updated_at": now})
    repo.insert_agent(row)
    repo.insert_steps([{"request_id": rid, "step_id": s["step_id"], "status": "Draft", "owner": None,
                        "due_date": None, "completed_date": None, "notes": None, "updated_by": user,
                        "updated_at": now} for s in repo.list_step_defs()])
    _log(repo, rid, user, "submitted", {"agent_name": row["agent_name"]})
    return repo.get_agent(rid)


def get_agent(repo, rid, today=None):
    a = repo.get_agent(rid)
    if a is None:
        raise KeyError(rid)
    return _with_progress(repo, a, today or date.today())


def list_agents(repo, today=None, include_steps=False):
    """All agents with progress attached. Reads every step in one query."""
    defs = repo.list_step_defs()
    today = today or date.today()
    by_agent = {}
    for st in repo.list_steps():
        by_agent.setdefault(st["request_id"], []).append(st)
    out = []
    for a in repo.list_agents():
        steps = by_agent.get(a["request_id"], [])
        row = _with_progress(repo, a, today, defs, steps)
        if include_steps:
            row["steps"] = steps
        out.append(row)
    return out


def update_request(repo, rid, changes, user, role, expected_updated_at, min_questions=10):
    agent = repo.get_agent(rid)
    if agent is None:
        raise KeyError(rid)
    if not can_edit(agent, user, role):
        raise Forbidden("You can only edit requests you submitted, manage, advise, or own.")
    changes = dict(changes)
    if COE_ONLY_FIELDS & set(changes) and role != "coe":
        raise Forbidden("Only the Genie COE assigns the COE advisor.")
    target = changes.pop("target_date", "__absent__")
    errors = validate_intake(changes, min_questions=min_questions, partial=True)
    if errors:
        raise ValidationFailed(errors)
    fields = _coerce(changes)
    rebaseline = None
    if target != "__absent__":
        fields["target_date"] = _parse_date(target, "target_date")
        if agent["portfolio_status"] in LOCKED_TARGET_STATUSES and fields["target_date"] != agent.get("target_date"):
            if role != "coe":
                raise Forbidden("Once implementation starts, only the Genie COE can re-baseline the target date.")
            rebaseline = {"from": agent.get("target_date"), "to": fields["target_date"]}
    fields.update({"updated_by": user, "updated_at": _bump(agent["updated_at"])})
    if not repo.update_agent(rid, fields, expected_updated_at):
        raise Conflict("Someone else changed this request. Reload to see their changes.")
    _log(repo, rid, user, "updated", {k: v for k, v in fields.items() if k not in ("updated_by", "updated_at")})
    if rebaseline:
        _log(repo, rid, user, "rebaselined", rebaseline)
    return repo.get_agent(rid)


def change_status(repo, rid, status, user, role, today=None, note=None):
    if role != "coe":
        raise Forbidden("Only the Genie COE changes portfolio status.")
    if status not in PORTFOLIO_STATUSES:
        raise ValidationFailed({"portfolio_status": f"Pick one of: {', '.join(PORTFOLIO_STATUSES)}."})
    if status == "Deferred" and not (note or "").strip():
        raise ValidationFailed({"note": "Give a reason when deferring a request."})
    agent = repo.get_agent(rid)
    if agent is None:
        raise KeyError(rid)
    fields = {"portfolio_status": status, "updated_by": user, "updated_at": _bump(agent["updated_at"])}
    if note is not None:
        fields["status_note"] = note
    if status == "In Production" and not agent.get("go_live_date"):
        fields["go_live_date"] = today or date.today()
    repo.force_update_agent(rid, fields)
    _log(repo, rid, user, "status_changed", {"from": agent["portfolio_status"], "to": status, "note": note})
    return repo.get_agent(rid)


def update_step(repo, rid, step_id, changes, user, role, today=None):
    agent = repo.get_agent(rid)
    if agent is None:
        raise KeyError(rid)
    if not can_edit(agent, user, role):
        raise Forbidden("You can only update steps on requests you submitted, manage, advise, or own.")
    unknown = set(changes) - STEP_FIELDS
    if unknown:
        raise ValidationFailed({k: "Not a step field." for k in unknown})
    step = repo.get_step(rid, int(step_id))
    if step is None:
        raise KeyError(f"{rid} step {step_id}")
    defs = {s["step_id"]: s for s in repo.list_step_defs()}
    fields = {}
    if "status" in changes:
        if changes["status"] not in STEP_STATUSES:
            raise ValidationFailed({"status": f"Pick one of: {', '.join(STEP_STATUSES)}."})
        if changes["status"] == "Complete" and defs[int(step_id)]["is_coe_gate"] and step["status"] != "Complete":
            raise Forbidden("COE gate steps are completed by approving a review. Use Submit for COE review.")
        fields["status"] = changes["status"]
        if changes["status"] == "Complete" and step["status"] != "Complete":
            fields["completed_date"] = today or date.today()
        elif changes["status"] != "Complete":
            fields["completed_date"] = None
    if "due_date" in changes:
        fields["due_date"] = _parse_date(changes["due_date"], "due_date")
    for k in ("owner", "notes"):
        if k in changes:
            fields[k] = (changes[k] or None)
    fields.update({"updated_by": user, "updated_at": _now()})
    repo.update_step(rid, int(step_id), fields)
    _log(repo, rid, user, "step_updated", {"step": defs[int(step_id)]["step_name"],
                                            **{k: v for k, v in fields.items() if k not in ("updated_by", "updated_at")}})
    return repo.get_step(rid, int(step_id))


# --- COE gate reviews -------------------------------------------------------

def _step_defs_by_id(repo):
    return {s["step_id"]: s for s in repo.list_step_defs()}


def submit_for_review(repo, rid, step_id, user, role, note=None, today=None):
    agent = repo.get_agent(rid)
    if agent is None:
        raise KeyError(rid)
    if not can_edit(agent, user, role):
        raise Forbidden("Only the team on this agent can submit it for COE review.")
    defs = _step_defs_by_id(repo)
    sd = defs.get(int(step_id))
    if sd is None:
        raise KeyError(f"{rid} step {step_id}")
    if not sd["is_coe_gate"]:
        raise ValidationFailed({"step_id": "Only COE gate steps go to review."})
    step = repo.get_step(rid, int(step_id))
    if step["status"] == "Complete":
        raise ValidationFailed({"step_id": "This gate is already approved."})
    if repo.list_reviews(rid=rid, decision="Pending") and any(
            r["step_id"] == int(step_id) for r in repo.list_reviews(rid=rid, decision="Pending")):
        raise ValidationFailed({"step_id": "This gate is already waiting for COE review."})
    now = _now()
    review = {"review_id": str(uuid.uuid4()), "request_id": rid, "step_id": int(step_id),
              "submitted_by": user, "submitted_at": now, "submission_note": (note or None),
              "decision": "Pending", "decided_by": None, "decided_at": None, "decision_comment": None,
              "checklist": None}
    repo.insert_review(review)
    repo.update_step(rid, int(step_id), {"status": "Ready", "updated_by": user, "updated_at": now})
    _log(repo, rid, user, "review_submitted", {"step": sd["step_name"], "note": note})
    return repo.get_review(review["review_id"])


def decide_review(repo, review_id, decision, user, role, comment=None, checklist=None, today=None):
    if role != "coe":
        raise Forbidden("Only the Genie COE review team decides gate reviews.")
    review = repo.get_review(review_id)
    if review is None:
        raise KeyError(review_id)
    if review["decision"] != "Pending":
        raise ValidationFailed({"decision": "This review has already been decided."})
    if decision not in REVIEW_DECISIONS:
        raise ValidationFailed({"decision": f"Pick one of: {', '.join(REVIEW_DECISIONS)}."})
    defs = _step_defs_by_id(repo)
    sd = defs[review["step_id"]]
    items = GATE_CHECKLISTS.get(sd["step_key"], [])
    checklist = {k: bool(v) for k, v in (checklist or {}).items() if k in items}
    if decision == "Approved" and not all(checklist.get(i) for i in items):
        raise ValidationFailed({"checklist": "Confirm every checklist item before approving."})
    if decision == "Changes Requested" and not (comment or "").strip():
        raise ValidationFailed({"comment": "Tell the team what to change."})
    now, today = _now(), (today or date.today())
    repo.update_review(review_id, {"decision": decision, "decided_by": user, "decided_at": now,
                                   "decision_comment": (comment or None), "checklist": json.dumps(checklist)})
    rid, sid = review["request_id"], review["step_id"]
    if decision == "Approved":
        repo.update_step(rid, sid, {"status": "Complete", "completed_date": today, "updated_by": user, "updated_at": now})
        if sd["step_key"] == "go_live":
            agent = repo.get_agent(rid)
            repo.force_update_agent(rid, {"portfolio_status": "In Production",
                                          "go_live_date": agent.get("go_live_date") or today,
                                          "updated_by": user, "updated_at": _bump(agent["updated_at"])})
    else:
        repo.update_step(rid, sid, {"status": "Work in Progress", "completed_date": None, "updated_by": user, "updated_at": now})
    _log(repo, rid, user, "review_decided", {"step": sd["step_name"], "decision": decision, "comment": comment})
    return repo.get_review(review_id)


def list_reviews(repo, rid):
    defs = _step_defs_by_id(repo)
    return [{**r, "step_name": defs[r["step_id"]]["step_name"], "step_key": defs[r["step_id"]]["step_key"]}
            for r in repo.list_reviews(rid=rid)]


def review_queue(repo, today=None):
    """Everything waiting on the Genie COE."""
    today = today or date.today()
    defs = _step_defs_by_id(repo)
    agents = {a["request_id"]: a for a in list_agents(repo, today=today)}
    pending = []
    for r in repo.list_reviews(decision="Pending"):
        a = agents.get(r["request_id"], {})
        submitted = r["submitted_at"].date() if hasattr(r["submitted_at"], "date") else today
        pending.append({**r, "agent_name": a.get("agent_name"), "business_area": a.get("business_area"),
                        "coe_advisor_name": a.get("coe_advisor_name"), "step_name": defs[r["step_id"]]["step_name"],
                        "step_key": defs[r["step_id"]]["step_key"],
                        "checklist_items": GATE_CHECKLISTS.get(defs[r["step_id"]]["step_key"], []),
                        "waiting_days": (today - submitted).days})
    new_demands = sorted((a for a in agents.values() if a["portfolio_status"] == "New Demand"),
                         key=lambda a: a["created_at"])
    needs_attention = sorted(
        (a for a in agents.values() if a["portfolio_status"] in ("Implementation", "Pilot")
         and a["progress"] and a["progress"]["health"] != "On Track"),
        key=lambda a: -len(a["progress"]["overdue_step_names"]))
    unassigned = [a for a in agents.values()
                  if a["portfolio_status"] in ("Ready to Implement", "Implementation", "Pilot") and not a.get("coe_advisor_name")]
    return {"pending_reviews": pending, "new_demands": new_demands, "needs_attention": needs_attention,
            "unassigned_advisor": unassigned}


# --- COE admin: glossary and step wording -----------------------------------

def list_glossary(repo):
    return repo.list_glossary()


def update_glossary_term(repo, key, changes, user, role):
    if role != "coe":
        raise Forbidden("Only the Genie COE edits the glossary.")
    bad = set(changes) - GLOSSARY_EDIT_FIELDS
    if bad:
        raise ValidationFailed({k: "Can't edit this field." for k in bad})
    if "definition" in changes and not (changes["definition"] or "").strip():
        raise ValidationFailed({"definition": "Definition can't be empty."})
    t = repo.update_glossary_term(key, {k: (v or "").strip() for k, v in changes.items()})
    if t is None:
        raise KeyError(key)
    return t


def update_step_def(repo, step_id, changes, user, role):
    if role != "coe":
        raise Forbidden("Only the Genie COE edits lifecycle steps.")
    bad = set(changes) - STEP_DEF_EDIT_FIELDS
    if bad:
        raise ValidationFailed({k: "Can't edit this field." for k in bad})
    if "step_name" in changes and not (changes["step_name"] or "").strip():
        raise ValidationFailed({"step_name": "Step name can't be empty."})
    s = repo.update_step_def(int(step_id), {k: (v or "").strip() for k, v in changes.items()})
    if s is None:
        raise KeyError(step_id)
    return s
