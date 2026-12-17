from tracker.intake import INTAKE_SECTIONS, ROLE_FIELDS, all_fields, validate_intake


def valid_payload(**over):
    p = {
        "agent_name": "Claims Denials",
        "business_area": "Claims",
        "requester_name": "Pat Doe",
        "requester_team": "Claims Analytics",
        "business_owner_name": "Lee Smith",
        "business_owner_email": "lee.smith@example.org",
        "business_owner_signoff": True,
        "audience_description": "Claims supervisors",
        "use_case_summary": "Track denial trends",
        "business_questions": "\n".join(f"Question {i}?" for i in range(10)),
        "decisions_informed": "Where to focus rework",
    }
    p.update(over)
    return p


def test_sections_mirror_ih_intake_form():
    titles = [s["title"] for s in INTAKE_SECTIONS]
    assert titles == [
        "Requestor Information",
        "Business Ownership",
        "Audience and Exposure",
        "Use Case Definition",
        "Operational Readiness",
        "Data and Semantic Alignment",
        "Risk and Compliance",
    ]


def test_every_field_has_label_type_and_description():
    for f in all_fields():
        assert f["label"] and f["type"] and f["description"], f["key"]
    keys = [f["key"] for f in all_fields()]
    assert len(keys) == len(set(keys))


def test_role_fields_include_coe_advisor():
    keys = {f["key"] for f in ROLE_FIELDS}
    assert {"pm_name", "executive_sponsor", "champion", "coe_advisor_name", "coe_advisor_email"} <= keys


def test_valid_payload_has_no_errors():
    assert validate_intake(valid_payload()) == {}


def test_business_owner_is_a_hard_gate():
    errs = validate_intake(valid_payload(business_owner_name="", business_owner_signoff=False))
    assert "business_owner_name" in errs
    assert "business_owner_signoff" in errs


def test_requires_minimum_business_questions():
    errs = validate_intake(valid_payload(business_questions="One?\nTwo?\n\n"))
    assert "at least 10" in errs["business_questions"]
    assert validate_intake(valid_payload(business_questions="a\nb"), min_questions=2) == {}


def test_rejects_bad_email_and_negative_counts():
    errs = validate_intake(valid_payload(business_owner_email="nope", users_at_rollout=-3))
    assert "business_owner_email" in errs
    assert "users_at_rollout" in errs


def test_unknown_keys_are_rejected():
    errs = validate_intake(valid_payload(portfolio_status="In Production"))
    assert "portfolio_status" in errs
