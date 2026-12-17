from datetime import date

import pytest

from tracker.repository import InMemoryRepository


@pytest.fixture
def repo():
    return InMemoryRepository()


@pytest.fixture
def today():
    return date(2026, 10, 21)


def intake(**over):
    p = {
        "agent_name": "Claims Denials",
        "business_area": "Claims",
        "requester_name": "Pat Doe",
        "requester_team": "Claims Analytics",
        "business_owner_name": "Lee Smith",
        "business_owner_email": "lee@example.org",
        "business_owner_signoff": True,
        "audience_description": "Claims supervisors",
        "use_case_summary": "Track denial trends",
        "business_questions": "\n".join(f"Q{i}?" for i in range(10)),
        "decisions_informed": "Rework focus",
    }
    p.update(over)
    return p
