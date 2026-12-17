"""In-memory storage, used by the unit tests and local demo mode.

PostgresRepository (tracker/pg_repository.py) implements the same interface
on Lakebase.
"""
import copy
from datetime import datetime

from tracker.glossary import DEFAULT_TERMS
from tracker.lifecycle import DEFAULT_STEPS

TS_FMT = "%Y-%m-%d %H:%M:%S.%f"


def ts_str(value):
    """Canonical millisecond-precision timestamp string used for edit conflict checks."""
    if value is None:
        return None
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "").replace("T", " "))
    if value.tzinfo is not None:
        value = value.replace(tzinfo=None)
    return value.strftime(TS_FMT)[:-3]


def format_request_id(n):
    return f"GAR-{n:04d}"


class InMemoryRepository:
    def __init__(self):
        self.agents, self.steps, self.activity, self.reviews = {}, {}, [], {}
        self.step_defs = copy.deepcopy(DEFAULT_STEPS)
        self.glossary = {t["term_key"]: dict(t) for t in DEFAULT_TERMS}
        self._seq = 0

    # -- reference data -----------------------------------------------------
    def list_step_defs(self):
        return copy.deepcopy(sorted(self.step_defs, key=lambda s: s["step_order"]))

    def update_step_def(self, step_id, fields):
        for s in self.step_defs:
            if s["step_id"] == step_id:
                s.update(fields)
                return dict(s)
        return None

    def list_glossary(self):
        return sorted((dict(t) for t in self.glossary.values()), key=lambda t: t["sort_order"])

    def update_glossary_term(self, key, fields):
        if key not in self.glossary:
            return None
        self.glossary[key].update(fields)
        return dict(self.glossary[key])

    # -- agents -------------------------------------------------------------
    def next_request_id(self):
        self._seq += 1
        return format_request_id(self._seq)

    def insert_agent(self, row):
        self.agents[row["request_id"]] = dict(row)

    def get_agent(self, rid):
        a = self.agents.get(rid)
        return dict(a) if a else None

    def list_agents(self):
        return [dict(a) for a in self.agents.values()]

    def update_agent(self, rid, fields, expected_updated_at):
        a = self.agents.get(rid)
        if a is None or ts_str(a["updated_at"]) != ts_str(expected_updated_at):
            return False
        a.update(fields)
        return True

    def force_update_agent(self, rid, fields):
        self.agents[rid].update(fields)

    # -- steps --------------------------------------------------------------
    def insert_steps(self, rows):
        for r in rows:
            self.steps[(r["request_id"], r["step_id"])] = dict(r)

    def list_steps(self, rid=None):
        return [dict(s) for (r, _), s in sorted(self.steps.items()) if rid is None or r == rid]

    def get_step(self, rid, step_id):
        s = self.steps.get((rid, step_id))
        return dict(s) if s else None

    def update_step(self, rid, step_id, fields):
        self.steps[(rid, step_id)].update(fields)

    # -- reviews ------------------------------------------------------------
    def insert_review(self, row):
        self.reviews[row["review_id"]] = dict(row)

    def get_review(self, review_id):
        r = self.reviews.get(review_id)
        return dict(r) if r else None

    def update_review(self, review_id, fields):
        self.reviews[review_id].update(fields)

    def list_reviews(self, rid=None, decision=None):
        out = [dict(r) for r in self.reviews.values()
               if (rid is None or r["request_id"] == rid) and (decision is None or r["decision"] == decision)]
        return sorted(out, key=lambda r: r["submitted_at"])

    # -- activity -----------------------------------------------------------
    def insert_activity(self, row):
        self.activity.append(dict(row))

    def list_activity(self, rid):
        return sorted((dict(e) for e in self.activity if e["request_id"] == rid),
                      key=lambda e: e["event_ts"], reverse=True)

    # -- bulk ---------------------------------------------------------------
    def bulk_load(self, agents, steps, activity, reviews=()):
        for a in agents:
            self.agents[a["request_id"]] = dict(a)
            self._seq = max(self._seq, int(a["request_id"].split("-")[1]))
        self.insert_steps(steps)
        self.activity.extend(dict(e) for e in activity)
        for r in reviews:
            self.insert_review(r)
