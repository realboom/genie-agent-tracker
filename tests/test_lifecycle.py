from datetime import date

from tracker.lifecycle import (
    DEFAULT_STEPS,
    STEP_STATUSES,
    compute_progress,
    health_for_overdue,
)

TODAY = date(2026, 10, 21)


def steps(*statuses, due=None):
    """Build step rows in lifecycle order with the given statuses."""
    rows = []
    for i, s in enumerate(statuses):
        rows.append({
            "step_id": DEFAULT_STEPS[i]["step_id"],
            "status": s,
            "due_date": (due[i] if due else None),
        })
    return rows


def test_default_steps_in_order():
    names = [s["step_name"] for s in DEFAULT_STEPS]
    assert names == [
        "Complete Pre-Training Material",
        "Schedule Training",
        "Complete Discovery App & Develop Prototype Genie Agent",
        "Build / Finalize Gold Data Sources / Metric Views",
        "Initial COE Review (Prototype Readiness)",
        "Genie Agent Access & Security Provisioning",
        "Pilot Genie Agent Phase 1",
        "Pilot Genie Agent Phase 2",
        "Go Live",
    ]
    assert [s["step_order"] for s in DEFAULT_STEPS] == list(range(1, 10))


def test_coe_gates_are_flagged():
    gates = [s["step_name"] for s in DEFAULT_STEPS if s["is_coe_gate"]]
    assert gates == ["Initial COE Review (Prototype Readiness)", "Go Live"]


def test_step_statuses():
    assert STEP_STATUSES == ["Draft", "Ready", "Work in Progress", "Complete"]


def test_health_thresholds_match_weekly_update():
    assert health_for_overdue(0) == "On Track"
    assert health_for_overdue(1) == "At Risk"
    assert health_for_overdue(2) == "Delayed"
    assert health_for_overdue(4) == "Delayed"


def test_progress_current_step_is_first_incomplete_in_order():
    rows = steps("Complete", "Complete", "Work in Progress", "Draft", "Draft", "Draft", "Draft", "Draft", "Draft")
    p = compute_progress(rows, today=TODAY)
    assert p["current_step_name"] == "Complete Discovery App & Develop Prototype Genie Agent"
    assert p["current_step_status"] == "Work in Progress"
    assert p["completed_steps"] == 2
    assert p["total_steps"] == 9
    assert p["percent_complete"] == 22  # round(2/9*100)


def test_steps_can_complete_out_of_order():
    # Ryan's update shows MSK with COE review done before discovery; current step
    # is still the first incomplete one in lifecycle order.
    rows = steps("Complete", "Complete", "Work in Progress", "Draft", "Complete", "Draft", "Draft", "Draft", "Draft")
    p = compute_progress(rows, today=TODAY)
    assert p["completed_steps"] == 3
    assert p["current_step_name"] == "Complete Discovery App & Develop Prototype Genie Agent"


def test_overdue_counts_incomplete_steps_past_due_only():
    due = [date(2026, 9, 1), date(2026, 9, 5), date(2026, 10, 1), date(2026, 10, 20),
           date(2026, 10, 21), date(2026, 11, 1), None, date(2026, 10, 2), None]
    rows = steps("Complete", "Complete", "Work in Progress", "Draft", "Draft", "Draft", "Draft", "Draft", "Draft", due=due)
    p = compute_progress(rows, today=TODAY)
    # step 3 (10/1) and step 4 (10/20) and step 8 (10/2) are overdue; due today is not overdue
    assert p["overdue_step_names"] == [
        "Complete Discovery App & Develop Prototype Genie Agent",
        "Build / Finalize Gold Data Sources / Metric Views",
        "Pilot Genie Agent Phase 2",
    ]
    assert p["health"] == "Delayed"


def test_all_complete_is_live_and_on_track():
    rows = steps(*["Complete"] * 9)
    p = compute_progress(rows, today=TODAY)
    assert p["percent_complete"] == 100
    assert p["current_step_name"] is None
    assert p["health"] == "On Track"


def test_due_dates_accept_iso_strings():
    due = ["2026-10-01"] + [None] * 8
    rows = steps("Draft", *["Draft"] * 8, due=due)
    p = compute_progress(rows, today=TODAY)
    assert p["overdue_step_names"] == ["Complete Pre-Training Material"]
    assert p["health"] == "At Risk"
