"""Lakebase (Postgres) schema for the tracker.

Every table, column, and view column carries a COMMENT. Keys are real,
enforced PRIMARY KEY / FOREIGN KEY constraints, and status columns have CHECK
constraints so bad values can't be written even outside the app.
"""
import re

from tracker.intake import all_fields
from tracker.lifecycle import PORTFOLIO_STATUSES, REVIEW_DECISIONS, STEP_STATUSES

_PG_TYPES = {"text": "TEXT", "longtext": "TEXT", "email": "TEXT", "select": "TEXT",
             "bool": "BOOLEAN", "int": "INTEGER", "date": "DATE"}
TS = "TIMESTAMP(3)"  # UTC, millisecond precision so edit-conflict versions round-trip exactly


def _col(name, type_, comment, not_null=False, extra=""):
    return {"name": name, "type": type_, "comment": comment, "not_null": not_null, "extra": extra}


def _in(values):
    return "(" + ", ".join("'" + v.replace("'", "''") + "'" for v in values) + ")"


_agent_cols = [_col("request_id", "TEXT", "Unique Genie Agent request ID (GAR-0001 style).", True)]
_agent_cols += [_col(f["key"], _PG_TYPES[f["type"]], f["description"]) for f in all_fields()]
_agent_cols += [
    _col("portfolio_status", "TEXT", "Portfolio status: New Demand, Ready to Implement, Implementation, Pilot, In Production, or Deferred.",
         True, f"CHECK (portfolio_status IN {_in(PORTFOLIO_STATUSES)})"),
    _col("target_date", "DATE", "Target go-live date. Only the Genie COE can change it once implementation starts."),
    _col("go_live_date", "DATE", "Date the production agent went live (set when the Go Live gate is approved)."),
    _col("status_note", "TEXT", "Latest COE note on status, such as a deferral reason or decision needed."),
    _col("created_by", "TEXT", "Email of the user who submitted the request."),
    _col("created_at", TS, "When the request was submitted (UTC)."),
    _col("updated_by", "TEXT", "Email of the user who last changed the request."),
    _col("updated_at", TS, "When the request was last changed (UTC). Used for edit conflict checks.", True),
]

TABLES = [
    {"name": "genie_agents", "pk": ["request_id"], "fks": [],
     "comment": "One row per Genie Agent request: intake form answers, roles, portfolio status, and dates.",
     "columns": _agent_cols},
    {"name": "lifecycle_steps", "pk": ["step_id"], "fks": [],
     "comment": "Reference list of the lifecycle steps every Genie Agent moves through, in order. The COE can edit names and descriptions.",
     "columns": [
         _col("step_id", "INTEGER", "Unique step ID.", True),
         _col("step_key", "TEXT", "Stable machine-readable step key.", True, "UNIQUE"),
         _col("step_name", "TEXT", "Step name shown to users.", True),
         _col("description", "TEXT", "What happens during this step."),
         _col("step_order", "INTEGER", "Position of the step in the lifecycle (1 is first).", True),
         _col("is_coe_gate", "BOOLEAN", "True if the step completes only through an approved COE review.", True),
     ]},
    {"name": "agent_steps", "pk": ["request_id", "step_id"],
     "fks": [("request_id", "genie_agents", "request_id", "ON DELETE CASCADE"), ("step_id", "lifecycle_steps", "step_id", "")],
     "comment": "One row per Genie Agent per lifecycle step: status, owner, due date, and completion.",
     "columns": [
         _col("request_id", "TEXT", "Genie Agent request this step belongs to.", True),
         _col("step_id", "INTEGER", "Lifecycle step.", True),
         _col("status", "TEXT", "Step status: Draft, Ready, Work in Progress, or Complete.", True,
              f"CHECK (status IN {_in(STEP_STATUSES)})"),
         _col("owner", "TEXT", "Person responsible for the step."),
         _col("due_date", "DATE", "Date the step is due. Incomplete steps past this date count as overdue."),
         _col("completed_date", "DATE", "Date the step was marked complete."),
         _col("notes", "TEXT", "Working notes for the step."),
         _col("updated_by", "TEXT", "Email of the user who last changed the step."),
         _col("updated_at", TS, "When the step was last changed (UTC)."),
     ]},
    {"name": "gate_reviews", "pk": ["review_id"],
     "fks": [("request_id", "genie_agents", "request_id", "ON DELETE CASCADE"), ("step_id", "lifecycle_steps", "step_id", "")],
     "comment": "COE gate reviews: a team submits a gate step, and a Genie COE member approves it or requests changes.",
     "columns": [
         _col("review_id", "TEXT", "Unique review ID (UUID).", True),
         _col("request_id", "TEXT", "Genie Agent request under review.", True),
         _col("step_id", "INTEGER", "COE gate step being reviewed.", True),
         _col("submitted_by", "TEXT", "Email of the team member who submitted the gate for review."),
         _col("submitted_at", TS, "When the gate was submitted (UTC)."),
         _col("submission_note", "TEXT", "Note from the team for the reviewer."),
         _col("decision", "TEXT", "Pending, Approved, or Changes Requested.", True,
              f"CHECK (decision IN {_in(['Pending'] + REVIEW_DECISIONS)})"),
         _col("decided_by", "TEXT", "Email of the COE member who decided."),
         _col("decided_at", TS, "When the decision was made (UTC)."),
         _col("decision_comment", "TEXT", "Reviewer comment; required when changes are requested."),
         _col("checklist", "TEXT", "JSON object of checklist item to true/false, as confirmed by the reviewer."),
     ]},
    {"name": "agent_activity", "pk": ["event_id"], "fks": [("request_id", "genie_agents", "request_id", "ON DELETE CASCADE")],
     "comment": "Audit log of every change to a Genie Agent request, its steps, and its reviews.",
     "columns": [
         _col("event_id", "TEXT", "Unique event ID (UUID).", True),
         _col("request_id", "TEXT", "Genie Agent request the event belongs to.", True),
         _col("event_ts", TS, "When the change happened (UTC).", True),
         _col("actor", "TEXT", "Email of the user who made the change."),
         _col("action", "TEXT", "Type of change, such as submitted, status_changed, step_updated, or review_decided."),
         _col("details", "TEXT", "JSON describing what changed."),
     ]},
    {"name": "glossary_terms", "pk": ["term_key"], "fks": [],
     "comment": "Plain-language definitions shown in the app's Guide and info tips. The COE can edit them.",
     "columns": [
         _col("term_key", "TEXT", "Stable machine-readable key for the term.", True),
         _col("category", "TEXT", "Group the term appears under: Roles, Portfolio statuses, Health, Lifecycle steps, or Other terms.", True),
         _col("term", "TEXT", "The term as shown to users.", True),
         _col("definition", "TEXT", "Short definition.", True),
         _col("details", "TEXT", "More detail: what the role does, what counts for a status, or when a step is done."),
         _col("sort_order", "INTEGER", "Display order within the Guide.", True),
     ]},
]

COLUMN_TYPES = {t["name"]: {c["name"]: c["type"] for c in t["columns"]} for t in TABLES}

VIEW_COLUMNS = [
    ("request_id", "Genie Agent request ID."),
    ("agent_name", "Genie Agent name."),
    ("business_area", "Business domain the agent serves."),
    ("portfolio_status", "Portfolio status of the agent."),
    ("target_date", "Target go-live date."),
    ("pm_name", "Project manager."),
    ("coe_advisor_name", "Genie COE advisor (buddy) for the team."),
    ("executive_sponsor", "Executive sponsor."),
    ("business_owner_name", "Business owner."),
    ("step_order", "Position of the step in the lifecycle."),
    ("step_name", "Lifecycle step name."),
    ("is_coe_gate", "True if the step completes only through an approved COE review."),
    ("step_status", "Step status: Draft, Ready, Work in Progress, or Complete."),
    ("step_owner", "Person responsible for the step."),
    ("due_date", "Date the step is due."),
    ("completed_date", "Date the step was completed."),
    ("is_overdue", "True if the step is incomplete and past its due date."),
]

_IDENT = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


def check_identifier(name):
    if not _IDENT.match(name or ""):
        raise ValueError(f"Invalid Postgres identifier: {name!r}")
    return name


def _lit(text):
    return "'" + str(text).replace("'", "''") + "'"


def ddl_statements(schema):
    s = check_identifier(schema)
    out = [f"CREATE SCHEMA IF NOT EXISTS {s}",
           f"COMMENT ON SCHEMA {s} IS {_lit('Genie Agent intake and lifecycle tracker.')}",
           f"CREATE SEQUENCE IF NOT EXISTS {s}.request_id_seq",
           f"COMMENT ON SEQUENCE {s}.request_id_seq IS {_lit('Source of the number in GAR-0001 style request IDs.')}"]
    for t in TABLES:
        cols = []
        for c in t["columns"]:
            nn = " NOT NULL" if c["not_null"] else ""
            extra = f" {c['extra']}" if c["extra"] else ""
            cols.append(f"  {c['name']} {c['type']}{nn}{extra}")
        cols.append(f"  CONSTRAINT pk_{t['name']} PRIMARY KEY ({', '.join(t['pk'])})")
        for col, ref_t, ref_c, on_delete in t["fks"]:
            cols.append(f"  CONSTRAINT fk_{t['name']}_{col} FOREIGN KEY ({col}) REFERENCES {s}.{ref_t} ({ref_c})"
                        + (f" {on_delete}" if on_delete else ""))
        out.append(f"CREATE TABLE IF NOT EXISTS {s}.{t['name']} (\n" + ",\n".join(cols) + "\n)")
        out.append(f"COMMENT ON TABLE {s}.{t['name']} IS {_lit(t['comment'])}")
        for c in t["columns"]:
            out.append(f"COMMENT ON COLUMN {s}.{t['name']}.{c['name']} IS {_lit(c['comment'])}")
    out.append(f"CREATE INDEX IF NOT EXISTS ix_gate_reviews_pending ON {s}.gate_reviews (decision, submitted_at)")
    out.append(f"CREATE INDEX IF NOT EXISTS ix_agent_activity_request ON {s}.agent_activity (request_id, event_ts DESC)")
    out.append(f"""CREATE OR REPLACE VIEW {s}.v_agent_step_status ({', '.join(n for n, _ in VIEW_COLUMNS)}) AS
SELECT a.request_id, a.agent_name, a.business_area, a.portfolio_status, a.target_date,
  a.pm_name, a.coe_advisor_name, a.executive_sponsor, a.business_owner_name,
  l.step_order, l.step_name, l.is_coe_gate, st.status, st.owner, st.due_date, st.completed_date,
  (st.status <> 'Complete' AND st.due_date < CURRENT_DATE)
FROM {s}.genie_agents a
JOIN {s}.agent_steps st ON st.request_id = a.request_id
JOIN {s}.lifecycle_steps l ON l.step_id = st.step_id""")
    out.append(f"COMMENT ON VIEW {s}.v_agent_step_status IS "
               f"{_lit('One row per Genie Agent per step with step names and an overdue flag, for dashboards and reporting.')}")
    for n, c in VIEW_COLUMNS:
        out.append(f"COMMENT ON COLUMN {s}.v_agent_step_status.{n} IS {_lit(c)}")
    return out
