import pytest

from app import create_app
from tests.conftest import intake
from tracker.lifecycle import GATE_CHECKLISTS
from tracker.repository import InMemoryRepository


def make(today, real=("kiara@example.org", "coe"), demo=False):
    repo = InMemoryRepository()
    who = {"email": real[0], "role": real[1]}
    app = create_app(repo=repo, identity=lambda req: (who["email"], who["role"]), today=lambda: today, demo_mode=demo)
    c = app.test_client()
    c.who, c.repo = who, repo
    return c


@pytest.fixture
def coe(today):
    return make(today)


def test_me_lists_personas_and_view_as_downgrades(coe):
    me = coe.get("/api/me").get_json()
    assert me["role"] == "coe" and me["real_role"] == "coe" and me["demo_mode"] is False
    assert [p["id"] for p in me["personas"]] == ["self-coe", "self-member"]
    me2 = coe.get("/api/me", headers={"X-View-As": "self-member"}).get_json()
    assert me2["role"] == "member" and me2["persona"] == "self-member"
    assert coe.get("/api/review-queue", headers={"X-View-As": "self-member"}).status_code == 403


def test_member_cannot_escalate_with_header(today):
    c = make(today, real=("pat@example.org", "member"))
    assert c.get("/api/me", headers={"X-View-As": "demo-coe"}).get_json()["role"] == "member"
    assert c.get("/api/review-queue", headers={"X-View-As": "self-coe"}).status_code == 403


def test_demo_mode_personas_switch_identity(today):
    c = make(today, real=("pat@example.org", "member"), demo=True)
    me = c.get("/api/me", headers={"X-View-As": "demo-coe"}).get_json()
    assert me["role"] == "coe" and me["email"] == "avery.chen@example.org" and me["demo_mode"] is True


def test_review_flow_over_http(coe):
    rid = coe.post("/api/agents", json=intake()).get_json()["request_id"]
    r = coe.post(f"/api/agents/{rid}/steps/5/review", json={"note": "ready"})
    assert r.status_code == 201
    rv = r.get_json()["review_id"]
    q = coe.get("/api/review-queue").get_json()
    assert q["pending_reviews"][0]["review_id"] == rv and q["pending_reviews"][0]["checklist_items"]
    bad = coe.post(f"/api/reviews/{rv}/decision", json={"decision": "Approved", "checklist": {}})
    assert bad.status_code == 400 and "checklist" in bad.get_json()["errors"]
    ok = coe.post(f"/api/reviews/{rv}/decision", json={"decision": "Approved",
                  "checklist": {i: True for i in GATE_CHECKLISTS["initial_coe_review"]}})
    assert ok.status_code == 200
    d = coe.get(f"/api/agents/{rid}").get_json()
    assert d["reviews"][0]["decision"] == "Approved"
    assert next(s for s in d["steps"] if s["step_id"] == 5)["status"] == "Complete"


def test_glossary_and_step_admin(coe):
    g = coe.get("/api/glossary").get_json()
    assert g["terms"] and g["detail_labels"]["Roles"] == "What they do"
    key = g["terms"][0]["term_key"]
    assert coe.patch(f"/api/glossary/{key}", json={"definition": "Edited"}, headers={"X-View-As": "self-member"}).status_code == 403
    assert coe.patch(f"/api/glossary/{key}", json={"definition": "Edited"}).get_json()["definition"] == "Edited"
    assert coe.patch("/api/steps/2", json={"description": "Booked"}).get_json()["description"] == "Booked"
    assert coe.get("/api/config").get_json()["steps"][1]["description"] == "Booked"


def test_weekly_is_coe_only(coe):
    assert coe.get("/api/weekly").status_code == 200
    assert coe.get("/api/weekly", headers={"X-View-As": "self-member"}).status_code == 403
    assert coe.get("/api/weekly.html", headers={"X-View-As": "self-member"}).status_code == 403


def test_agents_flag_mine(today):
    c = make(today, real=("pat@example.org", "member"))
    c.post("/api/agents", json=intake())
    c.who["email"] = "other@example.org"
    c.post("/api/agents", json=intake(agent_name="Other"))
    c.who["email"] = "pat@example.org"
    mine = {a["agent_name"]: a["is_mine"] for a in c.get("/api/agents").get_json()}
    assert mine == {"Claims Denials": True, "Other": False}


def test_config_exposes_checklists(coe):
    cfg = coe.get("/api/config").get_json()
    assert set(cfg["gate_checklists"]) == {"initial_coe_review", "go_live"}
