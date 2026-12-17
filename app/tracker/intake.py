"""Genie Agent intake form: one spec drives the form UI, validation, and the
table columns.

The sections follow a typical enterprise Genie Agent intake (requestor, ownership,
audience, use case, readiness, data alignment, risk). Approvals (business owner,
panel review, COE checklist) are tracked as lifecycle steps instead of form fields.
"""
import re

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _f(key, label, type_, description, required=False, **extra):
    return {"key": key, "label": label, "type": type_, "description": description, "required": required, **extra}


INTAKE_SECTIONS = [
    {"id": "requestor", "title": "Requestor Information", "filled_by": "Requestor", "fields": [
        _f("requester_name", "Requester name", "text", "Person submitting the request.", True),
        _f("requester_team", "Team / department", "text", "Team the requester belongs to.", True),
        _f("requester_role", "Role", "text", "Requester's job role."),
        _f("requested_timeline", "Requested go-live", "date", "When the requester would like the agent live."),
    ]},
    {"id": "ownership", "title": "Business Ownership", "filled_by": "Requestor", "hard_gate": True, "fields": [
        _f("business_owner_name", "Business owner", "text", "Business owner who sponsors the agent. Required: no business owner, no agent.", True),
        _f("business_owner_role", "Business owner role", "text", "Business owner's role or title."),
        _f("business_owner_email", "Business owner email", "email", "Business owner's email address.", True),
        _f("business_owner_signoff", "Business owner commits to the work", "bool",
           "Business owner agrees to help write benchmark questions and validate accuracy.", True),
    ]},
    {"id": "audience", "title": "Audience and Exposure", "filled_by": "Requestor", "fields": [
        _f("audience_description", "Who will use this agent?", "longtext", "Roles, team size, and technical comfort of the intended users.", True),
        _f("internal_only", "Internal users only", "bool", "True if only internal staff will use the agent."),
        _f("users_at_rollout", "Users at rollout", "int", "Estimated number of users at first rollout."),
        _f("users_at_scale", "Users at scale", "int", "Estimated number of users at full scale (used for warehouse sizing)."),
    ]},
    {"id": "use_case", "title": "Use Case Definition", "filled_by": "Requestor", "fields": [
        _f("agent_name", "Genie Agent name", "text", "Short name for the agent, usually the business domain.", True),
        _f("business_area", "Business area", "select", "Business domain the agent serves.", True,
           options=["Claims", "Member Services", "Pharmacy", "Care Management", "Provider Network",
                    "Quality & Stars", "Finance", "Enrollment & Billing", "Risk Adjustment", "Other"]),
        _f("use_case_summary", "Use case summary", "longtext", "What problem the agent solves.", True),
        _f("business_questions", "Example business questions", "longtext",
           "Real questions the team asks today, one per line.", True, min_lines=True),
        _f("decisions_informed", "Decisions informed", "longtext", "Decisions the answers will inform.", True),
        _f("reports_replaced", "Reports or tools replaced", "longtext", "Existing reports, dashboards, or tools this supplements or replaces."),
    ]},
    {"id": "operations", "title": "Operational Readiness", "filled_by": "Requestor", "fields": [
        _f("maintainer_after_launch", "Maintainer after launch", "text", "Who will maintain the agent after go-live."),
        _f("refresh_frequency", "Data refresh frequency", "text", "How often the underlying data refreshes."),
        _f("sla_expectations", "Accuracy and availability expectations", "longtext", "SLA expectations for accuracy and availability."),
    ]},
    {"id": "data", "title": "Data and Semantic Alignment", "filled_by": "Genie Agent builder", "fields": [
        _f("data_sources", "Unity Catalog sources", "longtext", "Gold-layer tables or views the agent will use."),
        _f("existing_metric_views", "Existing metric views", "longtext", "Metric views that already define key metrics."),
        _f("data_quality_caveats", "Known data quality caveats", "longtext", "Known data quality issues or caveats."),
    ]},
    {"id": "risk", "title": "Risk and Compliance", "filled_by": "Genie Agent builder", "fields": [
        _f("contains_phi", "Contains PHI / PII", "bool", "True if the data includes PHI or PII."),
        _f("rls_masking_required", "Row-level security or masking required", "bool", "True if row filters or column masks are required."),
        _f("regulatory_notes", "Regulatory considerations", "longtext", "HIPAA, state-specific, or other regulatory notes."),
    ]},
]

ROLE_FIELDS = [
    _f("champion", "Champion", "text", "Business champion for the request."),
    _f("pm_name", "Project manager", "text", "Project manager driving delivery."),
    _f("pm_email", "Project manager email", "email", "Project manager's email address."),
    _f("executive_sponsor", "Executive sponsor", "text", "Executive sponsor for the agent."),
    _f("coe_advisor_name", "COE advisor", "text", "Genie COE advisor (buddy) guiding the team through curation and review."),
    _f("coe_advisor_email", "COE advisor email", "email", "COE advisor's email address."),
]


def all_fields():
    return [f for s in INTAKE_SECTIONS for f in s["fields"]] + ROLE_FIELDS


_FIELDS = {f["key"]: f for f in all_fields()}


def validate_intake(payload, min_questions=10, partial=False):
    """Return {field_key: error message}. Empty dict means valid.

    partial=True validates only the keys present (for edits).
    """
    errors = {}
    for key in payload:
        if key not in _FIELDS:
            errors[key] = "Not an intake field."
    for key, f in _FIELDS.items():
        if partial and key not in payload:
            continue
        val = payload.get(key)
        blank = val is None or (isinstance(val, str) and not val.strip())
        if f["type"] == "bool":
            if f["required"] and val is not True:
                errors[key] = f"{f['label']} is required."
            continue
        if blank:
            if f["required"]:
                errors[key] = f"{f['label']} is required."
            continue
        if f["type"] == "email" and not EMAIL_RE.match(str(val).strip()):
            errors[key] = "Enter a valid email address."
        elif f["type"] == "int":
            try:
                if int(val) < 0:
                    errors[key] = "Must be zero or more."
            except (TypeError, ValueError):
                errors[key] = "Must be a whole number."
        elif f["type"] == "select" and val not in f["options"]:
            errors[key] = "Pick one of the listed options."
        elif f.get("min_lines"):
            lines = [ln for ln in str(val).splitlines() if ln.strip()]
            if len(lines) < min_questions:
                errors[key] = f"List at least {min_questions} questions, one per line ({len(lines)} so far)."
    return errors
