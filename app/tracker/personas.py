""""View as" switching for demos.

- A real COE member can always preview the app as a regular member (a
  downgrade, so it is safe in any deployment).
- When DEMO_MODE is on, anyone can switch between sample personas that match
  the seeded sample data. Never turn DEMO_MODE on for a real rollout: it lets
  any user act as a COE member.
"""

DEMO_PERSONAS = [
    {"id": "demo-coe", "label": "COE reviewer", "email": "avery.chen@example.org", "role": "coe",
     "description": "Genie COE review team member and COE advisor on two sample agents."},
    {"id": "demo-pm", "label": "PM on an agent", "email": "jamie.ortiz@example.org", "role": "member",
     "description": "Project manager for Pharmacy Benefit Utilization: can edit that agent and submit its gates."},
    {"id": "demo-viewer", "label": "Business user", "email": "business.viewer@example.org", "role": "member",
     "description": "Not on any agent: can browse the portfolio and submit a new request."},
]


def available_personas(real_email, real_role, demo_mode):
    if demo_mode:
        return [dict(p) for p in DEMO_PERSONAS]
    if real_role == "coe":
        return [
            {"id": "self-coe", "label": "Me (COE)", "email": real_email, "role": "coe",
             "description": "Your real access."},
            {"id": "self-member", "label": "Me as a member", "email": real_email, "role": "member",
             "description": "Preview what non-COE users see. You won't be able to make COE decisions."},
        ]
    return []


def resolve(real_email, real_role, requested_id, demo_mode):
    """Return (email, role, active_persona_id) for this request."""
    for p in available_personas(real_email, real_role, demo_mode):
        if p["id"] == requested_id:
            return p["email"], p["role"], p["id"]
    return real_email, real_role, None
