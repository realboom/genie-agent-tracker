from datetime import date

import pytest

from tests.conftest import intake
from tracker import service
from tracker.service import Conflict, Forbidden, ValidationFailed

COE = ("coe@example.org", "coe")
PAT = ("pat@example.org", "member")
STRANGER = ("someone@example.org", "member")


def submit(repo, today, **over):
    return service.submit_request(repo, intake(**over), user=PAT[0], today=today)


def test_submit_creates_new_demand_with_all_draft_steps(repo, today):
    a = submit(repo, today)
    assert a["request_id"] == "GAR-0001"
    assert a["portfolio_status"] == "New Demand"
    assert a["created_by"] == "pat@example.org"
    steps = repo.list_steps(a["request_id"])
    assert len(steps) == 9 and {s["status"] for s in steps} == {"Draft"}
    assert repo.list_activity(a["request_id"])[0]["action"] == "submitted"
    assert submit(repo, today, agent_name="Second")["request_id"] == "GAR-0002"


def test_submit_rejects_invalid_intake(repo, today):
    with pytest.raises(ValidationFailed) as e:
        submit(repo, today, business_owner_signoff=False)
    assert "business_owner_signoff" in e.value.errors


def test_only_coe_changes_portfolio_status(repo, today):
    rid = submit(repo, today)["request_id"]
    with pytest.raises(Forbidden):
        service.change_status(repo, rid, "Ready to Implement", user=PAT[0], role=PAT[1], today=today)
    a = service.change_status(repo, rid, "Ready to Implement", user=COE[0], role=COE[1], today=today, note="Approved")
    assert a["portfolio_status"] == "Ready to Implement"
    assert a["status_note"] == "Approved"
    with pytest.raises(ValidationFailed):
        service.change_status(repo, rid, "Bogus", user=COE[0], role=COE[1], today=today)


def test_moving_to_production_stamps_go_live_date(repo, today):
    rid = submit(repo, today)["request_id"]
    a = service.change_status(repo, rid, "In Production", user=COE[0], role=COE[1], today=today)
    assert a["go_live_date"] == today


def test_requester_can_edit_but_stranger_cannot(repo, today):
    a = submit(repo, today)
    rid, ts = a["request_id"], a["updated_at"]
    b = service.update_request(repo, rid, {"use_case_summary": "New"}, user=PAT[0], role=PAT[1], expected_updated_at=ts)
    assert b["use_case_summary"] == "New"
    with pytest.raises(Forbidden):
        service.update_request(repo, rid, {"use_case_summary": "x"}, user=STRANGER[0], role=STRANGER[1], expected_updated_at=b["updated_at"])


def test_pm_and_coe_advisor_get_edit_rights(repo, today):
    a = submit(repo, today)
    rid = a["request_id"]
    a = service.update_request(repo, rid, {"pm_email": "pm@example.org", "coe_advisor_email": "adv@example.org"},
                               user=COE[0], role=COE[1], expected_updated_at=a["updated_at"])
    for who in ("pm@example.org", "adv@example.org", "lee@example.org"):
        a = service.update_request(repo, rid, {"refresh_frequency": who}, user=who, role="member", expected_updated_at=a["updated_at"])


def test_only_coe_assigns_coe_advisor(repo, today):
    a = submit(repo, today)
    with pytest.raises(Forbidden):
        service.update_request(repo, a["request_id"], {"coe_advisor_name": "Me"}, user=PAT[0], role=PAT[1], expected_updated_at=a["updated_at"])


def test_stale_edit_is_a_conflict(repo, today):
    a = submit(repo, today)
    service.update_request(repo, a["request_id"], {"use_case_summary": "v2"}, user=PAT[0], role=PAT[1], expected_updated_at=a["updated_at"])
    with pytest.raises(Conflict):
        service.update_request(repo, a["request_id"], {"use_case_summary": "v3"}, user=PAT[0], role=PAT[1], expected_updated_at=a["updated_at"])


def test_edit_validates_fields(repo, today):
    a = submit(repo, today)
    with pytest.raises(ValidationFailed):
        service.update_request(repo, a["request_id"], {"business_owner_email": "bad"}, user=PAT[0], role=PAT[1], expected_updated_at=a["updated_at"])


def test_update_step_sets_and_clears_completed_date(repo, today):
    rid = submit(repo, today)["request_id"]
    s = service.update_step(repo, rid, 1, {"status": "Complete"}, user=PAT[0], role=PAT[1], today=today)
    assert s["completed_date"] == today
    s = service.update_step(repo, rid, 1, {"status": "Work in Progress", "due_date": "2026-11-01", "notes": "redo"}, user=PAT[0], role=PAT[1], today=today)
    assert s["completed_date"] is None and s["due_date"] == date(2026, 11, 1)


def test_gate_steps_cannot_be_completed_directly(repo, today):
    rid = submit(repo, today)["request_id"]
    for who in (PAT, COE):
        with pytest.raises(Forbidden):
            service.update_step(repo, rid, 5, {"status": "Complete"}, user=who[0], role=who[1], today=today)
    # other edits to a gate step are fine
    assert service.update_step(repo, rid, 5, {"status": "Work in Progress"}, user=PAT[0], role=PAT[1], today=today)["status"] == "Work in Progress"


def test_update_step_rejects_bad_values(repo, today):
    rid = submit(repo, today)["request_id"]
    with pytest.raises(ValidationFailed):
        service.update_step(repo, rid, 1, {"status": "Done"}, user=PAT[0], role=PAT[1], today=today)
    with pytest.raises(ValidationFailed):
        service.update_step(repo, rid, 1, {"due_date": "not-a-date"}, user=PAT[0], role=PAT[1], today=today)
    with pytest.raises(ValidationFailed):
        service.update_step(repo, rid, 1, {"priority": "high"}, user=PAT[0], role=PAT[1], today=today)


def test_list_agents_attaches_progress(repo, today):
    rid = submit(repo, today)["request_id"]
    service.update_step(repo, rid, 1, {"status": "Complete"}, user=PAT[0], role=PAT[1], today=today)
    service.update_step(repo, rid, 2, {"due_date": "2026-10-01"}, user=PAT[0], role=PAT[1], today=today)
    a = service.list_agents(repo, today=today)[0]
    assert a["progress"]["completed_steps"] == 1
    assert a["progress"]["health"] == "At Risk"
    assert a["progress"]["current_step_name"] == "Schedule Training"


def test_unknown_request_raises(repo, today):
    with pytest.raises(KeyError):
        service.get_agent(repo, "GAR-9999", today=today)


def test_list_agents_reads_steps_once(repo, today):
    for i in range(3):
        submit(repo, today, agent_name=f"A{i}")
    calls = []
    orig = repo.list_steps
    repo.list_steps = lambda rid=None: calls.append(rid) or orig(rid)
    agents = service.list_agents(repo, today=today)
    assert len(agents) == 3 and calls == [None]
