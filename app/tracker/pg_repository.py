"""Lakebase (Postgres) storage.

The app connects as its own service principal. When the Lakebase database is
bound as an app resource, Databricks Apps injects PGHOST / PGPORT /
PGDATABASE / PGUSER and gives the service principal a Postgres role. The
password is a short-lived OAuth token minted with
`w.postgres.generate_database_credential(endpoint=...)`; a fresh token is
minted whenever the pool opens a new connection, and connections are
recycled well inside the token lifetime.

All SQL is parameterized. Table and column names come only from the fixed
schema spec in tracker/schema.py.
"""
import os
import threading
import time

from tracker.glossary import DEFAULT_TERMS
from tracker.lifecycle import DEFAULT_STEPS
from tracker.repository import format_request_id, ts_str
from tracker.schema import COLUMN_TYPES, TABLES, check_identifier, ddl_statements

TOKEN_TTL_SECONDS = 40 * 60       # tokens last about an hour; refresh early
CONNECTION_MAX_LIFETIME = 30 * 60  # recycle pooled connections before their token ages out


class TokenSource:
    """Caches the Lakebase OAuth token and refreshes it before it expires."""

    def __init__(self, workspace_client, endpoint):
        self.w, self.endpoint = workspace_client, endpoint
        self._token, self._expires, self._lock = None, 0.0, threading.Lock()

    def __call__(self):
        with self._lock:
            if not self._token or time.time() > self._expires:
                self._token = self.w.postgres.generate_database_credential(endpoint=self.endpoint).token
                self._expires = time.time() + TOKEN_TTL_SECONDS
            return self._token


class PostgresRepository:
    def __init__(self, conninfo, token_source, schema="genie_tracker", min_size=1, max_size=8):
        import psycopg
        from psycopg.rows import dict_row
        from psycopg_pool import ConnectionPool

        self.schema = check_identifier(schema)
        tokens = token_source

        class _TokenConnection(psycopg.Connection):
            @classmethod
            def connect(cls, conninfo="", **kwargs):
                kwargs["password"] = tokens()
                return super().connect(conninfo, **kwargs)

        self.pool = ConnectionPool(
            conninfo=conninfo + f" options='-c search_path={self.schema}'",
            connection_class=_TokenConnection, kwargs={"row_factory": dict_row, "autocommit": True},
            min_size=min_size, max_size=max_size, max_lifetime=CONNECTION_MAX_LIFETIME,
            # Lakebase scales to zero when idle and closes open connections; check each connection before
            # handing it out (and replace it if it's dead) so the first request after idle doesn't fail.
            check=ConnectionPool.check_connection, open=True)
        self._step_defs = None

    @classmethod
    def from_environment(cls, workspace_client, schema):
        """Build from the PG* variables Databricks Apps injects for a bound Lakebase database."""
        host, user = os.environ["PGHOST"], os.environ["PGUSER"]
        port, db = os.environ.get("PGPORT", "5432"), os.environ.get("PGDATABASE", "databricks_postgres")
        conninfo = f"host={host} port={port} dbname={db} user={user} sslmode=require"
        return cls(conninfo, TokenSource(workspace_client, os.environ["LAKEBASE_ENDPOINT"]), schema=schema)

    # -- plumbing ---------------------------------------------------------
    def _q(self, sql, params=None):
        with self.pool.connection() as conn:
            cur = conn.execute(sql, params or {})
            return cur.fetchall() if cur.description else []

    def _one(self, sql, params=None):
        rows = self._q(sql, params)
        return dict(rows[0]) if rows else None

    def _cols(self, table, row):
        unknown = set(row) - set(COLUMN_TYPES[table])
        if unknown:
            raise ValueError(f"Unknown {table} columns: {sorted(unknown)}")
        return list(row)

    def _insert(self, table, row):
        cols = self._cols(table, row)
        self._q(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('%(' + c + ')s' for c in cols)})", row)

    def _insert_many(self, table, rows):
        rows = [dict(r) for r in rows]
        if not rows:
            return
        cols = list(COLUMN_TYPES[table])
        sql = f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('%(' + c + ')s' for c in cols)})"
        with self.pool.connection() as conn:
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.executemany(sql, [{c: r.get(c) for c in cols} for r in rows])

    def _update(self, table, fields, where, where_params):
        cols = self._cols(table, fields)
        sets = ", ".join(f"{c} = %(set_{c})s" for c in cols)
        params = {f"set_{c}": fields[c] for c in cols} | where_params
        with self.pool.connection() as conn:
            return conn.execute(f"UPDATE {table} SET {sets} WHERE {where}", params).rowcount

    # -- setup ------------------------------------------------------------
    def ensure_schema(self):
        with self.pool.connection() as conn:
            with conn.transaction():
                for stmt in ddl_statements(self.schema):
                    conn.execute(stmt)
                with conn.cursor() as cur:
                    cur.executemany(
                        "INSERT INTO lifecycle_steps (step_id, step_key, step_name, description, step_order, is_coe_gate) "
                        "VALUES (%(step_id)s, %(step_key)s, %(step_name)s, %(description)s, %(step_order)s, %(is_coe_gate)s) "
                        "ON CONFLICT (step_id) DO NOTHING", DEFAULT_STEPS)
                    cur.executemany(
                        "INSERT INTO glossary_terms (term_key, category, term, definition, details, sort_order) "
                        "VALUES (%(term_key)s, %(category)s, %(term)s, %(definition)s, %(details)s, %(sort_order)s) "
                        "ON CONFLICT (term_key) DO NOTHING", DEFAULT_TERMS)

    def table_names(self):
        return [r["table_name"] for r in self._q(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = %(s)s ORDER BY 1", {"s": self.schema})]

    # -- reference data -----------------------------------------------------
    def list_step_defs(self):
        if self._step_defs is None:
            self._step_defs = [dict(r) for r in self._q("SELECT * FROM lifecycle_steps ORDER BY step_order")]
        return [dict(s) for s in self._step_defs]

    def update_step_def(self, step_id, fields):
        n = self._update("lifecycle_steps", fields, "step_id = %(sid)s", {"sid": step_id})
        self._step_defs = None
        return self._one("SELECT * FROM lifecycle_steps WHERE step_id = %(sid)s", {"sid": step_id}) if n else None

    def list_glossary(self):
        return [dict(r) for r in self._q("SELECT * FROM glossary_terms ORDER BY sort_order")]

    def update_glossary_term(self, key, fields):
        n = self._update("glossary_terms", fields, "term_key = %(k)s", {"k": key})
        return self._one("SELECT * FROM glossary_terms WHERE term_key = %(k)s", {"k": key}) if n else None

    # -- agents -------------------------------------------------------------
    def next_request_id(self):
        return format_request_id(self._one("SELECT nextval('request_id_seq') AS n")["n"])

    def insert_agent(self, row):
        self._insert("genie_agents", row)

    def get_agent(self, rid):
        return self._one("SELECT * FROM genie_agents WHERE request_id = %(rid)s", {"rid": rid})

    def list_agents(self):
        return [dict(r) for r in self._q("SELECT * FROM genie_agents ORDER BY request_id")]

    def update_agent(self, rid, fields, expected_updated_at):
        return self._update("genie_agents", fields, "request_id = %(rid)s AND updated_at = %(expected)s::timestamp",
                            {"rid": rid, "expected": ts_str(expected_updated_at)}) > 0

    def force_update_agent(self, rid, fields):
        self._update("genie_agents", fields, "request_id = %(rid)s", {"rid": rid})

    # -- steps --------------------------------------------------------------
    def insert_steps(self, rows):
        self._insert_many("agent_steps", rows)

    def list_steps(self, rid=None):
        if rid is None:
            return [dict(r) for r in self._q("SELECT * FROM agent_steps ORDER BY request_id, step_id")]
        return [dict(r) for r in self._q("SELECT * FROM agent_steps WHERE request_id = %(rid)s ORDER BY step_id", {"rid": rid})]

    def get_step(self, rid, step_id):
        return self._one("SELECT * FROM agent_steps WHERE request_id = %(rid)s AND step_id = %(sid)s",
                         {"rid": rid, "sid": step_id})

    def update_step(self, rid, step_id, fields):
        self._update("agent_steps", fields, "request_id = %(rid)s AND step_id = %(sid)s", {"rid": rid, "sid": step_id})

    # -- reviews ------------------------------------------------------------
    def insert_review(self, row):
        self._insert("gate_reviews", row)

    def get_review(self, review_id):
        return self._one("SELECT * FROM gate_reviews WHERE review_id = %(id)s", {"id": review_id})

    def update_review(self, review_id, fields):
        self._update("gate_reviews", fields, "review_id = %(id)s", {"id": review_id})

    def list_reviews(self, rid=None, decision=None):
        return [dict(r) for r in self._q(
            "SELECT * FROM gate_reviews WHERE (%(rid)s::text IS NULL OR request_id = %(rid)s) "
            "AND (%(d)s::text IS NULL OR decision = %(d)s) ORDER BY submitted_at", {"rid": rid, "d": decision})]

    # -- activity -----------------------------------------------------------
    def insert_activity(self, row):
        self._insert("agent_activity", row)

    def list_activity(self, rid):
        return [dict(r) for r in self._q(
            "SELECT * FROM agent_activity WHERE request_id = %(rid)s ORDER BY event_ts DESC", {"rid": rid})]

    # -- bulk ---------------------------------------------------------------
    def bulk_load(self, agents, steps, activity, reviews=()):
        agents = list(agents)
        self._insert_many("genie_agents", agents)
        self._insert_many("agent_steps", steps)
        self._insert_many("agent_activity", activity)
        self._insert_many("gate_reviews", reviews)
        if agents:
            top = max(int(a["request_id"].split("-")[1]) for a in agents)
            self._q("SELECT setval('request_id_seq', GREATEST(%(n)s, (SELECT last_value FROM request_id_seq)))", {"n": top})

    def close(self):
        self.pool.close()


__all__ = ["PostgresRepository", "TokenSource", "TABLES"]
