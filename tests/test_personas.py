from tracker.personas import DEMO_PERSONAS, available_personas, resolve


def test_no_switching_for_regular_members_outside_demo_mode():
    assert available_personas("pat@x.org", "member", demo_mode=False) == []
    assert resolve("pat@x.org", "member", "demo-coe", demo_mode=False) == ("pat@x.org", "member", None)


def test_real_coe_can_preview_as_member_but_never_escalate():
    ids = [p["id"] for p in available_personas("coe@x.org", "coe", demo_mode=False)]
    assert ids == ["self-coe", "self-member"]
    assert resolve("coe@x.org", "coe", "self-member", demo_mode=False) == ("coe@x.org", "member", "self-member")
    # demo personas are ignored outside demo mode
    assert resolve("coe@x.org", "coe", "demo-pm", demo_mode=False) == ("coe@x.org", "coe", None)


def test_demo_mode_offers_sample_personas():
    ps = available_personas("anyone@x.org", "member", demo_mode=True)
    ids = [p["id"] for p in ps]
    assert {"demo-coe", "demo-pm", "demo-viewer"} <= set(ids)
    pm = next(p for p in DEMO_PERSONAS if p["id"] == "demo-pm")
    assert resolve("anyone@x.org", "member", "demo-pm", demo_mode=True) == (pm["email"], "member", "demo-pm")
    assert resolve("anyone@x.org", "member", "demo-coe", demo_mode=True)[1] == "coe"
    assert resolve("anyone@x.org", "member", "bogus", demo_mode=True) == ("anyone@x.org", "member", None)
