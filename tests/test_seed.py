from tracker import service
from tracker.lifecycle import PORTFOLIO_STATUSES
from tracker.repository import InMemoryRepository
from tracker.seed import seed_sample_data


def test_seed_covers_every_status_and_health(today):
    repo = InMemoryRepository()
    seed_sample_data(repo, today=today)
    agents = service.list_agents(repo, today=today)
    assert {a["portfolio_status"] for a in agents} == set(PORTFOLIO_STATUSES)
    in_flight = [a for a in agents if a["portfolio_status"] in ("Implementation", "Pilot")]
    assert {a["progress"]["health"] for a in in_flight} == {"On Track", "At Risk", "Delayed"}
    assert all(a["coe_advisor_name"] for a in in_flight)
    live = [a for a in agents if a["portfolio_status"] == "In Production"]
    assert live and all(a["progress"]["percent_complete"] == 100 for a in live)


def test_seed_is_marked_as_sample(today):
    repo = InMemoryRepository()
    seed_sample_data(repo, today=today)
    assert all(a["status_note"].startswith("[Sample]") for a in repo.list_agents() if a["portfolio_status"] != "In Production")
    assert all(a["requester_team"] for a in repo.list_agents())


def test_seed_has_a_pending_review_for_the_queue(today):
    repo = InMemoryRepository()
    seed_sample_data(repo, today=today)
    q = service.review_queue(repo, today=today)
    assert [p["agent_name"] for p in q["pending_reviews"]] == ["Care Management Outreach"]
    assert q["new_demands"] and q["unassigned_advisor"]


def test_demo_personas_match_seeded_people(today):
    from tracker.personas import DEMO_PERSONAS
    repo = InMemoryRepository()
    seed_sample_data(repo, today=today)
    agents = repo.list_agents()
    pm = next(p for p in DEMO_PERSONAS if p["id"] == "demo-pm")
    pharm = next(a for a in agents if a["agent_name"] == "Pharmacy Benefit Utilization")
    assert pharm["pm_email"] == pm["email"]
    coe = next(p for p in DEMO_PERSONAS if p["id"] == "demo-coe")
    assert any(a["coe_advisor_email"] == coe["email"] for a in agents)
    viewer = next(p for p in DEMO_PERSONAS if p["id"] == "demo-viewer")
    assert not any(service.can_edit(a, viewer["email"], "member") for a in agents)


def test_seed_bulk_loads_with_few_writes(today):
    repo = InMemoryRepository()
    writes = []
    orig = repo.bulk_load
    repo.bulk_load = lambda *a: writes.append(1) or orig(*a)
    repo.insert_agent = lambda *a: (_ for _ in ()).throw(AssertionError("seed must not insert row by row"))
    seed_sample_data(repo, today=today)
    assert writes == [1]
    assert len(repo.list_agents()) == 9 and len(repo.list_steps()) == 81 and repo.reviews
