from datetime import date

from tests.conftest import intake
from tracker import service
from tracker.weekly import build_weekly_update, join_names, render_html

COE = "coe@example.org"


def make(repo, today, name, status, completed=(), overdue=(), extra=None):
    a = service.submit_request(repo, intake(agent_name=name, **(extra or {})), user="pat@example.org", today=today)
    rid = a["request_id"]
    from tracker.seed import _complete
    for sid in completed:
        _complete(repo, rid, sid, None, COE, today)
    for sid in overdue:
        service.update_step(repo, rid, sid, {"due_date": "2026-10-01", "status": "Work in Progress"}, user=COE, role="coe", today=today)
    if status not in ("New Demand", "In Production"):
        service.change_status(repo, rid, status, user=COE, role="coe", today=today, note="test")
    return rid


def test_join_names():
    assert join_names(["a"]) == "a"
    assert join_names(["a", "b"]) == "a and b"
    assert join_names(["a", "b", "c"]) == "a, b, and c"


def test_weekly_update_sections(repo, today):
    make(repo, today, "Pharmacy", "Pilot", completed=(1, 2, 3, 4, 5), overdue=(7, 8))
    make(repo, today, "Strategy", "Pilot", completed=(1, 2, 3, 4, 5))
    make(repo, today, "Marketing", "Implementation", completed=(1, 2), overdue=(5,))
    make(repo, today, "Payroll", "Ready to Implement", extra={"champion": "Eli", "pm_name": "Pat", "executive_sponsor": "Jim"})
    make(repo, today, "Finance", "In Production", completed=range(1, 10))
    make(repo, today, "Old idea", "Deferred")
    make(repo, today, "Brand new", "New Demand")

    u = build_weekly_update(repo, today=today)
    assert u["week_of"] == "October 21, 2026"
    assert u["summary"] == [("Deferred Demands", 1), ("New Demands", 1), ("Ready to Implement", 1),
                            ("Implementation", 1), ("Pilot", 2), ("In Production", 1), ("Total", 7)]
    assert [a["agent_name"] for a in u["recently_live"]] == ["Finance"]

    inflight = {a["agent_name"]: a for a in u["in_progress"]}
    assert set(inflight) == {"Pharmacy", "Strategy", "Marketing"}
    assert [a["agent_name"] for a in u["in_progress"]][0] in ("Pharmacy", "Strategy")  # sorted by percent desc
    assert inflight["Pharmacy"]["progress"]["health"] == "Delayed"
    assert inflight["Strategy"]["progress"]["health"] == "On Track"
    assert inflight["Marketing"]["progress"]["health"] == "At Risk"

    assert [r["agent_name"] for r in u["ready_to_implement"]] == ["Payroll"]
    assert u["key_risks"][0] == "Pharmacy has 2 overdue stories: Pilot Genie Agent Phase 1 and Pilot Genie Agent Phase 2."
    assert "Marketing has 1 overdue story: Initial COE Review (Prototype Readiness)." in u["key_risks"]
    assert "Confirm whether Pharmacy should keep its current target date or be re-baselined." in u["decisions"]
    assert "COE review clearance is needed for Marketing before the next pilot milestone can move forward." in u["decisions"]
    assert not any("Strategy" in d for d in u["decisions"])


def test_render_html_is_email_ready_and_escaped(repo, today):
    make(repo, today, "<script>x</script>", "Pilot", overdue=(1,))
    html = render_html(build_weekly_update(repo, today=today), app_url="https://app.example")
    assert "Weekly Genie Agent Update" in html
    assert "<script>x</script>" not in html and "&lt;script&gt;" in html
    assert "https://app.example/agents/GAR-0001" in html
