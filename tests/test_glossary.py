from tracker.glossary import DEFAULT_TERMS
from tracker.lifecycle import DEFAULT_STEPS, PORTFOLIO_STATUSES


def keys(cat):
    return {t["term"] for t in DEFAULT_TERMS if t["category"] == cat}


def test_glossary_explains_every_role_status_health_and_step():
    assert {"Requester", "Business owner", "Champion", "Project manager (PM)", "Executive sponsor",
            "COE advisor", "Genie COE review team"} <= keys("Roles")
    assert set(PORTFOLIO_STATUSES) == keys("Portfolio statuses")
    assert {"On Track", "At Risk", "Delayed"} == keys("Health")
    assert {s["step_name"] for s in DEFAULT_STEPS} == keys("Lifecycle steps")


def test_terms_are_complete_and_unique():
    ks = [t["term_key"] for t in DEFAULT_TERMS]
    assert len(ks) == len(set(ks))
    for t in DEFAULT_TERMS:
        assert t["definition"].strip() and t["category"] and isinstance(t["sort_order"], int)
        assert "—" not in t["definition"] and "—" not in t.get("responsibilities", "")
