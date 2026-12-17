import pytest

from app import create_app
from tests.conftest import intake
from tracker.repository import InMemoryRepository


@pytest.fixture
def client(today):
    repo = InMemoryRepository()
    who = {"email": "pat@example.org", "role": "member"}
    app = create_app(repo=repo, identity=lambda req: (who["email"], who["role"]), today=lambda: today)
    c = app.test_client()
    c.who = who
    return c


def as_coe(c):
    c.who.update(email="coe@example.org", role="coe")


def test_me_and_config(client):
    me = client.get("/api/me").get_json()
    assert (me["email"], me["role"], me["personas"]) == ("pat@example.org", "member", [])
    cfg = client.get("/api/config").get_json()
    assert len(cfg["sections"]) == 7 and len(cfg["steps"]) == 9
    assert "Pilot" in cfg["portfolio_statuses"] and cfg["min_questions"] == 10


def test_submit_and_fetch(client):
    r = client.post("/api/agents", json=intake())
    assert r.status_code == 201
    rid = r.get_json()["request_id"]
    d = client.get(f"/api/agents/{rid}").get_json()
    assert d["agent"]["portfolio_status"] == "New Demand"
    assert d["can_edit"] is True
    assert len(d["steps"]) == 9 and d["steps"][0]["step_name"] == "Complete Pre-Training Material"
    assert d["activity"][0]["action"] == "submitted"
    assert client.get("/api/agents").get_json()[0]["progress"]["health"] == "On Track"


def test_validation_errors_are_400_with_field_map(client):
    r = client.post("/api/agents", json=intake(business_owner_name=""))
    assert r.status_code == 400 and "business_owner_name" in r.get_json()["errors"]


def test_edit_requires_if_match_and_detects_conflicts(client):
    rid = client.post("/api/agents", json=intake()).get_json()["request_id"]
    ts = client.get(f"/api/agents/{rid}").get_json()["agent"]["updated_at"]
    assert client.patch(f"/api/agents/{rid}", json={"use_case_summary": "x"}).status_code == 428
    ok = client.patch(f"/api/agents/{rid}", json={"use_case_summary": "x"}, headers={"If-Match": ts})
    assert ok.status_code == 200
    stale = client.patch(f"/api/agents/{rid}", json={"use_case_summary": "y"}, headers={"If-Match": ts})
    assert stale.status_code == 409 and stale.get_json()["stale"] is True


def test_status_change_is_coe_only(client):
    rid = client.post("/api/agents", json=intake()).get_json()["request_id"]
    assert client.post(f"/api/agents/{rid}/status", json={"status": "Pilot"}).status_code == 403
    as_coe(client)
    r = client.post(f"/api/agents/{rid}/status", json={"status": "Pilot", "note": "go"})
    assert r.status_code == 200 and r.get_json()["portfolio_status"] == "Pilot"


def test_step_update_and_unknown_ids(client):
    rid = client.post("/api/agents", json=intake()).get_json()["request_id"]
    r = client.patch(f"/api/agents/{rid}/steps/1", json={"status": "Complete"})
    assert r.status_code == 200 and r.get_json()["completed_date"] == "2026-10-21"
    assert client.patch(f"/api/agents/{rid}/steps/5", json={"status": "Complete"}).status_code == 403
    assert client.get("/api/agents/GAR-9999").status_code == 404
    assert client.patch(f"/api/agents/{rid}/steps/99", json={"status": "Ready"}).status_code == 404


def test_portfolio_counts(client):
    client.post("/api/agents", json=intake())
    p = client.get("/api/portfolio").get_json()
    assert p["by_status"]["New Demand"] == 1 and p["total"] == 1
    assert p["by_health"] == {"On Track": 0, "At Risk": 0, "Delayed": 0}  # only in-flight agents counted


def test_weekly_update_json_and_html(client):
    client.post("/api/agents", json=intake())
    assert client.get("/api/weekly").status_code == 403  # members can't see it
    as_coe(client)
    j = client.get("/api/weekly").get_json()
    assert j["summary"][-1] == ["Total", 1]
    h = client.get("/api/weekly.html")
    assert h.status_code == 200 and h.mimetype == "text/html" and "Portfolio Summary" in h.get_data(as_text=True)


def test_unknown_api_route_is_json_404(client):
    r = client.get("/api/nope")
    assert r.status_code == 404 and r.is_json
