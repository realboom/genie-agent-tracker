import re

import pytest

from tracker.intake import all_fields
from tracker.schema import TABLES, VIEW_COLUMNS, check_identifier, ddl_statements


def sql():
    return "\n".join(ddl_statements("genie_tracker"))


def test_every_table_column_and_view_column_has_a_comment():
    s = sql()
    for t in TABLES:
        assert t["comment"] and f"COMMENT ON TABLE genie_tracker.{t['name']} IS" in s
        for c in t["columns"]:
            assert c["comment"], f"{t['name']}.{c['name']}"
            assert f"COMMENT ON COLUMN genie_tracker.{t['name']}.{c['name']} IS" in s
    for n, c in VIEW_COLUMNS:
        assert c and f"COMMENT ON COLUMN genie_tracker.v_agent_step_status.{n} IS" in s


def test_agent_table_covers_every_intake_field():
    cols = {c["name"] for c in next(t for t in TABLES if t["name"] == "genie_agents")["columns"]}
    assert {f["key"] for f in all_fields()} <= cols


def test_keys_and_check_constraints():
    s = sql()
    for pk in ("pk_genie_agents PRIMARY KEY (request_id)", "pk_lifecycle_steps PRIMARY KEY (step_id)",
               "pk_agent_steps PRIMARY KEY (request_id, step_id)", "pk_gate_reviews PRIMARY KEY (review_id)",
               "pk_agent_activity PRIMARY KEY (event_id)", "pk_glossary_terms PRIMARY KEY (term_key)"):
        assert pk in s
    assert "FOREIGN KEY (request_id) REFERENCES genie_tracker.genie_agents (request_id) ON DELETE CASCADE" in s
    assert "FOREIGN KEY (step_id) REFERENCES genie_tracker.lifecycle_steps (step_id)" in s
    assert "CHECK (portfolio_status IN ('New Demand'" in s
    assert "CHECK (decision IN ('Pending', 'Approved', 'Changes Requested'))" in s


def test_comment_literals_are_escaped():
    for lit in re.findall(r"IS '((?:[^']|'')*)'", sql()):
        assert "'" not in lit.replace("''", "")


def test_schema_name_must_be_a_safe_identifier():
    assert check_identifier("genie_tracker") == "genie_tracker"
    for bad in ("Genie", "x; drop table y", "", "a-b"):
        with pytest.raises(ValueError):
            ddl_statements(bad)
