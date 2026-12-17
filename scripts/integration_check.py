"""End-to-end check of the Lakebase repository against a real workspace.

Runs as YOU (not the app) in a throwaway schema inside the tracker's Lakebase
database, exercises the full lifecycle, then drops the schema.

Usage:
  DATABRICKS_CONFIG_PROFILE=<profile> python scripts/integration_check.py <lakebase_project_id>
"""
import os
import sys
import time
import uuid
from datetime import date

sys.path.insert(0, "app")
sys.path.insert(0, ".")
import psycopg  # noqa: E402
from databricks.sdk import WorkspaceClient  # noqa: E402

from tests.conftest import intake  # noqa: E402
from tracker import service  # noqa: E402
from tracker.lifecycle import GATE_CHECKLISTS  # noqa: E402
from tracker.pg_repository import PostgresRepository, TokenSource  # noqa: E402
from tracker.schema import TABLES, VIEW_COLUMNS  # noqa: E402
from tracker.seed import seed_sample_data  # noqa: E402
from tracker.weekly import build_weekly_update, render_html  # noqa: E402

project = sys.argv[1]
w = WorkspaceClient()
endpoint = f"projects/{project}/branches/production/endpoints/primary"
host = w.postgres.get_endpoint(name=endpoint).status.hosts.host
me = w.current_user.me().user_name
schema = "itest_" + uuid.uuid4().hex[:8]
conninfo = f"host={host} port=5432 dbname=databricks_postgres user={me} sslmode=require"
repo = PostgresRepository(conninfo, TokenSource(w, endpoint), schema=schema)
checks = []


def check(name, cond):
    checks.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name)


t0 = time.time()
try:
    repo.ensure_schema()
    repo.ensure_schema()  # idempotent
    expected = {t["name"] for t in TABLES} | {"v_agent_step_status"}
    check("tables and view created (idempotent)", expected <= set(repo.table_names()))
    missing = repo._q("""SELECT c.table_name, c.column_name FROM information_schema.columns c
        JOIN pg_catalog.pg_class k ON k.relname = c.table_name
        JOIN pg_catalog.pg_namespace n ON n.oid = k.relnamespace AND n.nspname = c.table_schema
        WHERE c.table_schema = %(s)s AND col_description(k.oid, c.ordinal_position) IS NULL""", {"s": schema})
    check(f"every table, view, and column has a comment (missing: {[(m['table_name'], m['column_name']) for m in missing]})", not missing)
    cons = repo._q("SELECT constraint_type, count(*) AS n FROM information_schema.table_constraints "
                   "WHERE table_schema = %(s)s GROUP BY 1", {"s": schema})
    kinds = {c["constraint_type"]: c["n"] for c in cons}
    check(f"PK, FK, and CHECK constraints exist {kinds}", kinds.get("PRIMARY KEY") == 6 and kinds.get("FOREIGN KEY", 0) >= 5 and "CHECK" in kinds)
    check("reference data loaded (9 steps, glossary)", len(repo.list_step_defs()) == 9 and len(repo.list_glossary()) >= 30)

    seed_sample_data(repo)
    agents = service.list_agents(repo)
    check("sample portfolio bulk-loaded (9 agents, 81 steps, reviews)", len(agents) == 9 and len(repo.list_steps()) == 81 and repo.list_reviews())
    health = {a["progress"]["health"] for a in agents if a["portfolio_status"] in ("Implementation", "Pilot")}
    check(f"health computed {sorted(health)}", health == {"On Track", "At Risk", "Delayed"})
    q = service.review_queue(repo)
    check("review queue has the seeded pending review", [p["agent_name"] for p in q["pending_reviews"]] == ["Care Management Outreach"])

    a = service.submit_request(repo, intake(agent_name="Integration Test"), user="pat@example.org")
    check(f"sequence continues after seed ({a['request_id']})", a["request_id"] == "GAR-0010")
    b = service.update_request(repo, a["request_id"], {"use_case_summary": "edited"}, user="pat@example.org",
                               role="member", expected_updated_at=a["updated_at"])
    try:
        service.update_request(repo, a["request_id"], {"use_case_summary": "stale"}, user="pat@example.org",
                               role="member", expected_updated_at=a["updated_at"])
        check("stale edit rejected", False)
    except service.Conflict:
        check("current edit saved and stale edit rejected", b["use_case_summary"] == "edited")
    rv = service.submit_for_review(repo, a["request_id"], 5, user="pat@example.org", role="member", note="it's ready")
    d = service.decide_review(repo, rv["review_id"], "Approved", user="coe@example.org", role="coe",
                              checklist={i: True for i in GATE_CHECKLISTS["initial_coe_review"]})
    s5 = repo.get_step(a["request_id"], 5)
    check("gate review approve completes the step", d["decision"] == "Approved" and s5["status"] == "Complete" and s5["completed_date"] == date.today())
    try:
        with repo.pool.connection() as conn:
            conn.execute("UPDATE agent_steps SET status = 'Done' WHERE request_id = %(r)s AND step_id = 1", {"r": a["request_id"]})
        check("CHECK constraint blocks invalid status", False)
    except psycopg.errors.CheckViolation:
        check("CHECK constraint blocks invalid status", True)
    inj = service.submit_request(repo, intake(agent_name="x'); DROP TABLE genie_agents; --"), user="pat@example.org")
    check("SQL metacharacters stored as plain text", repo.get_agent(inj["request_id"])["agent_name"].startswith("x');"))
    key = repo.list_glossary()[0]["term_key"]
    service.update_glossary_term(repo, key, {"definition": "Edited by COE"}, user="coe@example.org", role="coe")
    repo.ensure_schema()
    check("COE glossary edits survive a restart", next(t for t in repo.list_glossary() if t["term_key"] == key)["definition"] == "Edited by COE")
    v = repo._one("SELECT count(*) AS n, count(*) FILTER (WHERE is_overdue) AS overdue FROM v_agent_step_status")
    check(f"status view queryable {v}", v["n"] == 99)
    u = build_weekly_update(repo)
    check("weekly update builds from Lakebase", u["summary"][-1] == ("Total", 11) and "Portfolio Summary" in render_html(u))
finally:
    with repo.pool.connection() as conn:
        conn.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
    repo.close()
    print(f"dropped schema {schema}; {time.time() - t0:.0f}s")

failed = [n for n, ok in checks if not ok]
print(f"\n{len(checks) - len(failed)}/{len(checks)} checks passed")
sys.exit(1 if failed else 0)
