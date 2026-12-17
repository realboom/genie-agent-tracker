"""COE review queue, gate decisions, triage, re-baselining, and COE-only admin."""
import pytest

from tests.conftest import intake
from tracker import service
from tracker.lifecycle import GATE_CHECKLISTS
from tracker.service import Forbidden, ValidationFailed

COE = ("coe@example.org", "coe")
PAT = ("pat@example.org", "member")


def new(repo, today, **over):
    return service.submit_request(repo, intake(**over), user=PAT[0], today=today)["request_id"]


def all_checked(step_key):
    return {item: True for item in GATE_CHECKLISTS[step_key]}


def test_every_gate_has_a_checklist():
    assert set(GATE_CHECKLISTS) == {"initial_coe_review", "go_live"}
    assert all(len(v) >= 4 for v in GATE_CHECKLISTS.values())


def test_builder_submits_gate_for_review_and_it_lands_in_queue(repo, today):
    rid = new(repo, today)
    r = service.submit_for_review(repo, rid, 5, user=PAT[0], role=PAT[1], note="Prototype ready", today=today)
    assert r["decision"] == "Pending" and r["submitted_by"] == PAT[0]
    assert repo.get_step(rid, 5)["status"] == "Ready"
    q = service.review_queue(repo, today=today)
    assert [p["review_id"] for p in q["pending_reviews"]] == [r["review_id"]]
    assert q["pending_reviews"][0]["step_name"] == "Initial COE Review (Prototype Readiness)"
    assert [d["request_id"] for d in q["new_demands"]] == [rid]


def test_only_gate_steps_can_be_submitted_and_only_once(repo, today):
    rid = new(repo, today)
    with pytest.raises(ValidationFailed):
        service.submit_for_review(repo, rid, 3, user=PAT[0], role=PAT[1], today=today)
    service.submit_for_review(repo, rid, 5, user=PAT[0], role=PAT[1], today=today)
    with pytest.raises(ValidationFailed):
        service.submit_for_review(repo, rid, 5, user=PAT[0], role=PAT[1], today=today)


def test_strangers_cannot_submit_reviews(repo, today):
    rid = new(repo, today)
    with pytest.raises(Forbidden):
        service.submit_for_review(repo, rid, 5, user="x@example.org", role="member", today=today)


def test_only_coe_decides_and_approval_needs_full_checklist(repo, today):
    rid = new(repo, today)
    rv = service.submit_for_review(repo, rid, 5, user=PAT[0], role=PAT[1], today=today)["review_id"]
    with pytest.raises(Forbidden):
        service.decide_review(repo, rv, "Approved", user=PAT[0], role=PAT[1], checklist=all_checked("initial_coe_review"), today=today)
    partial = all_checked("initial_coe_review")
    partial[next(iter(partial))] = False
    with pytest.raises(ValidationFailed):
        service.decide_review(repo, rv, "Approved", user=COE[0], role=COE[1], checklist=partial, today=today)
    d = service.decide_review(repo, rv, "Approved", user=COE[0], role=COE[1], checklist=all_checked("initial_coe_review"),
                              comment="Looks good", today=today)
    assert d["decision"] == "Approved" and d["decided_by"] == COE[0]
    s = repo.get_step(rid, 5)
    assert s["status"] == "Complete" and s["completed_date"] == today
    assert service.review_queue(repo, today=today)["pending_reviews"] == []
    with pytest.raises(ValidationFailed):  # already decided
        service.decide_review(repo, rv, "Approved", user=COE[0], role=COE[1], checklist=all_checked("initial_coe_review"), today=today)


def test_changes_requested_needs_comment_and_reopens_step(repo, today):
    rid = new(repo, today)
    rv = service.submit_for_review(repo, rid, 5, user=PAT[0], role=PAT[1], today=today)["review_id"]
    with pytest.raises(ValidationFailed):
        service.decide_review(repo, rv, "Changes Requested", user=COE[0], role=COE[1], comment="", today=today)
    service.decide_review(repo, rv, "Changes Requested", user=COE[0], role=COE[1], comment="Add out-of-scope questions", today=today)
    assert repo.get_step(rid, 5)["status"] == "Work in Progress"
    # builder can resubmit after changes
    assert service.submit_for_review(repo, rid, 5, user=PAT[0], role=PAT[1], today=today)["decision"] == "Pending"
    assert len(service.list_reviews(repo, rid)) == 2


def test_approving_go_live_puts_agent_in_production(repo, today):
    rid = new(repo, today)
    rv = service.submit_for_review(repo, rid, 9, user=PAT[0], role=PAT[1], today=today)["review_id"]
    service.decide_review(repo, rv, "Approved", user=COE[0], role=COE[1], checklist=all_checked("go_live"), today=today)
    a = repo.get_agent(rid)
    assert a["portfolio_status"] == "In Production" and a["go_live_date"] == today


def test_gate_steps_complete_only_through_review(repo, today):
    rid = new(repo, today)
    with pytest.raises(Forbidden):
        service.update_step(repo, rid, 5, {"status": "Complete"}, user=COE[0], role=COE[1], today=today)


def test_deferring_requires_a_reason(repo, today):
    rid = new(repo, today)
    with pytest.raises(ValidationFailed):
        service.change_status(repo, rid, "Deferred", user=COE[0], role=COE[1], today=today, note="  ")
    a = service.change_status(repo, rid, "Deferred", user=COE[0], role=COE[1], today=today, note="Gold tables not ready")
    assert a["status_note"] == "Gold tables not ready"


def test_target_date_locks_to_coe_once_implementation_starts(repo, today):
    rid = new(repo, today)
    a = repo.get_agent(rid)
    a = service.update_request(repo, rid, {"target_date": "2026-12-01"}, user=PAT[0], role=PAT[1], expected_updated_at=a["updated_at"])
    service.change_status(repo, rid, "Implementation", user=COE[0], role=COE[1], today=today)
    a = repo.get_agent(rid)
    with pytest.raises(Forbidden):
        service.update_request(repo, rid, {"target_date": "2027-01-15"}, user=PAT[0], role=PAT[1], expected_updated_at=a["updated_at"])
    a = service.update_request(repo, rid, {"target_date": "2027-01-15"}, user=COE[0], role=COE[1], expected_updated_at=a["updated_at"])
    assert str(a["target_date"]) == "2027-01-15"
    assert any(e["action"] == "rebaselined" for e in repo.list_activity(rid))


def test_coe_edits_glossary_and_step_wording(repo, today):
    terms = service.list_glossary(repo)
    key = terms[0]["term_key"]
    with pytest.raises(Forbidden):
        service.update_glossary_term(repo, key, {"definition": "x"}, user=PAT[0], role=PAT[1])
    t = service.update_glossary_term(repo, key, {"definition": "New wording"}, user=COE[0], role=COE[1])
    assert t["definition"] == "New wording"
    with pytest.raises(ValidationFailed):
        service.update_glossary_term(repo, key, {"term_key": "hack"}, user=COE[0], role=COE[1])
    with pytest.raises(Forbidden):
        service.update_step_def(repo, 3, {"description": "x"}, user=PAT[0], role=PAT[1])
    s = service.update_step_def(repo, 3, {"step_name": "Discovery & Prototype"}, user=COE[0], role=COE[1])
    assert s["step_name"] == "Discovery & Prototype"
    assert repo.list_step_defs()[2]["step_name"] == "Discovery & Prototype"
