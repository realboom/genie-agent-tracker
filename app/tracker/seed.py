"""Synthetic sample portfolio for demos. Every name is fictional.

Rows go through the normal service functions, so they pass the same intake
validation as real requests. Each row's status note starts with "[Sample]".
Dates are relative to today so health stays meaningful whenever you seed.
"""
from datetime import date, timedelta

from tracker import service

SEED_USER = "sample.data@example.org"


def _questions(topic):
    return "\n".join(f"What is the {m} for {topic} by {d}?" for m, d in [
        ("total volume", "month"), ("trend", "quarter"), ("top 10 drivers", "region"), ("rate", "plan type"),
        ("year-to-date total", "line of business"), ("change vs last year", "month"), ("average", "product"),
        ("count", "county"), ("share", "employer group"), ("open backlog", "week")])


_SAMPLES = [
    # name, area, status, completed steps, overdue steps (days late), advisor
    ("Claims Denials & Rework", "Claims", "Pilot", [1, 2, 3, 4, 5, 6], {7: 6}, "Jordan Reyes"),
    ("Member Services Call Drivers", "Member Services", "Pilot", [1, 2, 3, 4, 5, 6], {}, "Avery Chen"),
    ("Pharmacy Benefit Utilization", "Pharmacy", "Implementation", [1, 2], {3: 14, 4: 3}, "Jordan Reyes"),
    ("Care Management Outreach", "Care Management", "Implementation", [1, 2, 3, 4], {}, "Morgan Patel"),
    ("Quality & Stars Gap Closure", "Quality & Stars", "In Production", list(range(1, 10)), {}, "Avery Chen"),
    ("Provider Network Adequacy", "Provider Network", "Ready to Implement", [], {}, None),
    ("Medical Cost Trend", "Finance", "Ready to Implement", [], {}, None),
    ("Enrollment & Billing Reconciliation", "Enrollment & Billing", "New Demand", [], {}, None),
    ("Risk Adjustment Coding Gaps", "Risk Adjustment", "Deferred", [], {}, None),
]

_PEOPLE = ["Casey Morgan", "Riley Brooks", "Taylor Nguyen", "Jamie Ortiz", "Drew Carter",
           "Quinn Foster", "Rowan Hayes", "Skyler Diaz", "Parker Ellis"]


def seed_sample_data(target, today=None):
    """Build the sample portfolio in memory, then write it to the target in one bulk load."""
    from tracker.repository import InMemoryRepository
    repo = InMemoryRepository()
    _build(repo, today or date.today())
    target.bulk_load(repo.list_agents(), repo.list_steps(), repo.activity, list(repo.reviews.values()))


def _complete(repo, rid, sid, owner, coe, today):
    """Complete a step; COE gates go through a real submit-and-approve review."""
    from tracker.lifecycle import GATE_CHECKLISTS
    sd = next(s for s in repo.list_step_defs() if s["step_id"] == sid)
    if sd["is_coe_gate"]:
        r = service.submit_for_review(repo, rid, sid, user=coe, role="coe", note="[Sample] Ready for review.", today=today)
        service.decide_review(repo, r["review_id"], "Approved", user=coe, role="coe", comment="[Sample] Approved.",
                              checklist={i: True for i in GATE_CHECKLISTS[sd["step_key"]]}, today=today)
    else:
        service.update_step(repo, rid, sid, {"status": "Complete", "owner": owner}, user=coe, role="coe", today=today)


def _build(repo, today):
    coe = "coe.seed@example.org"
    for i, (name, area, status, done, overdue, advisor) in enumerate(_SAMPLES):
        owner = _PEOPLE[i]
        slug = owner.lower().replace(" ", ".")
        payload = {
            "agent_name": name, "business_area": area,
            "requester_name": _PEOPLE[(i + 3) % len(_PEOPLE)], "requester_team": f"{area} Analytics",
            "requester_role": "Data Analyst", "requested_timeline": (today + timedelta(days=60 + i * 10)).isoformat(),
            "business_owner_name": owner, "business_owner_role": f"Director, {area}",
            "business_owner_email": f"{slug}@example.org", "business_owner_signoff": True,
            "audience_description": f"{area} managers and analysts (about {20 + i * 5} people, mixed technical comfort).",
            "internal_only": True, "users_at_rollout": 6 + i, "users_at_scale": 40 + i * 15,
            "use_case_summary": f"Self-service answers on {area.lower()} performance without waiting on report requests.",
            "business_questions": _questions(area.lower()),
            "decisions_informed": f"Where to focus {area.lower()} staff and follow-up each week.",
            "reports_replaced": f"Weekly {area} Excel pack and the {area} Tableau dashboard.",
            "maintainer_after_launch": f"{area} Analytics team", "refresh_frequency": "Daily by 6 AM",
            "data_sources": f"gold.{area.lower().replace(' & ', '_').replace(' ', '_')}_fact (sample)",
            "contains_phi": area in ("Claims", "Pharmacy", "Care Management", "Risk Adjustment"),
            "rls_masking_required": area in ("Claims", "Pharmacy", "Care Management", "Risk Adjustment"),
            "champion": _PEOPLE[(i + 5) % len(_PEOPLE)], "pm_name": _PEOPLE[(i + 1) % len(_PEOPLE)],
            "pm_email": _PEOPLE[(i + 1) % len(_PEOPLE)].lower().replace(" ", ".") + "@example.org",
            "executive_sponsor": _PEOPLE[(i + 7) % len(_PEOPLE)],
        }
        a = service.submit_request(repo, payload, user=SEED_USER, today=today)
        rid = a["request_id"]
        extra = {"target_date": (today + timedelta(days=30 + i * 7)).isoformat()} if status in ("Implementation", "Pilot") else {}
        if advisor:
            extra.update(coe_advisor_name=advisor, coe_advisor_email=advisor.lower().replace(" ", ".") + "@example.org")
        if extra:
            service.update_request(repo, rid, extra, user=coe, role="coe", expected_updated_at=a["updated_at"])
        for sid in done:
            _complete(repo, rid, sid, advisor, coe, today)
        current = next((s for s in range(1, 10) if s not in done), None)
        if name == "Care Management Outreach":
            # one gate waiting in the COE Review Queue
            service.submit_for_review(repo, rid, current, user=payload["pm_email"], role="member",
                                      note="[Sample] Prototype tested in chat and agent mode; ready for review.", today=today)
        elif current and status in ("Implementation", "Pilot") and current not in overdue:
            service.update_step(repo, rid, current, {"status": "Work in Progress",
                                                     "due_date": (today + timedelta(days=10)).isoformat()},
                                user=coe, role="coe", today=today)
        for sid, late in overdue.items():
            service.update_step(repo, rid, sid, {"status": "Work in Progress" if sid == current else "Ready",
                                                 "due_date": (today - timedelta(days=late)).isoformat()},
                                user=coe, role="coe", today=today)
        if status == "In Production":
            continue  # the approved Go Live review already moved it to production
        note = {"Deferred": "[Sample] Deferred until the risk adjustment gold tables are rebuilt.",
                "Ready to Implement": "[Sample] Approved by the COE; waiting for a training slot."}.get(
            status, "[Sample] Synthetic demo row.")
        service.change_status(repo, rid, status, user=coe, role="coe", today=today - timedelta(days=25), note=note)
