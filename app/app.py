"""Genie Agent Tracker: Flask API + React frontend, run as a Databricks App.

Storage is Lakebase (Postgres), reached as the app's service principal. The
signed-in user's identity comes from the Databricks Apps forwarded headers,
and their role comes from their own (OBO) group membership. The optional
X-View-As header lets a COE member preview the member experience, or, in
DEMO_MODE only, switch between sample personas.
"""
import os
import time
from datetime import date, datetime

from flask import Flask, Response, jsonify, request, send_from_directory
from flask.json.provider import DefaultJSONProvider

from tracker import personas, service
from tracker.glossary import CATEGORY_DETAIL_LABEL
from tracker.intake import INTAKE_SECTIONS, ROLE_FIELDS
from tracker.lifecycle import GATE_CHECKLISTS, PORTFOLIO_STATUSES, REVIEW_DECISIONS, STEP_STATUSES
from tracker.repository import ts_str
from tracker.weekly import build_weekly_update, render_html

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
MIN_QUESTIONS = int(os.environ.get("MIN_INTAKE_QUESTIONS", "10"))


class _JSON(DefaultJSONProvider):
    def default(self, o):
        if isinstance(o, datetime):
            return ts_str(o)
        if isinstance(o, date):
            return o.isoformat()
        return super().default(o)


def create_app(repo, identity, today=date.today, app_url="", demo_mode=False):
    app = Flask(__name__, static_folder=None)
    app.json = _JSON(app)

    def who():
        """(email, role) for this request, after any allowed View As switch."""
        real_email, real_role = identity(request)
        email, role, _ = personas.resolve(real_email, real_role, request.headers.get("X-View-As"), demo_mode)
        return email, role

    def require_coe():
        email, role = who()
        if role != "coe":
            raise service.Forbidden("Only the Genie COE review team can see this.")
        return email, role

    def body():
        return request.get_json(force=True, silent=True) or {}

    @app.errorhandler(service.ValidationFailed)
    def _bad(e):
        return jsonify({"error": "Please fix the highlighted fields.", "errors": e.errors}), 400

    @app.errorhandler(service.Forbidden)
    def _forbidden(e):
        return jsonify({"error": str(e)}), 403

    @app.errorhandler(service.Conflict)
    def _conflict(e):
        return jsonify({"error": str(e), "stale": True}), 409

    @app.errorhandler(KeyError)
    def _missing(e):
        return jsonify({"error": f"Not found: {e.args[0] if e.args else ''}"}), 404

    # -- identity and configuration ----------------------------------------
    @app.get("/api/me")
    def me():
        real_email, real_role = identity(request)
        email, role, active = personas.resolve(real_email, real_role, request.headers.get("X-View-As"), demo_mode)
        return jsonify({"email": email, "role": role, "real_email": real_email, "real_role": real_role,
                        "persona": active, "personas": personas.available_personas(real_email, real_role, demo_mode),
                        "demo_mode": demo_mode})

    @app.get("/api/config")
    def config():
        return jsonify({"sections": INTAKE_SECTIONS, "role_fields": ROLE_FIELDS, "steps": repo.list_step_defs(),
                        "step_statuses": STEP_STATUSES, "portfolio_statuses": PORTFOLIO_STATUSES,
                        "review_decisions": REVIEW_DECISIONS, "gate_checklists": GATE_CHECKLISTS,
                        "min_questions": MIN_QUESTIONS})

    @app.get("/api/glossary")
    def glossary():
        return jsonify({"terms": service.list_glossary(repo), "detail_labels": CATEGORY_DETAIL_LABEL})

    @app.patch("/api/glossary/<key>")
    def edit_glossary(key):
        email, role = who()
        return jsonify(service.update_glossary_term(repo, key, body(), user=email, role=role))

    @app.patch("/api/steps/<int:sid>")
    def edit_step_def(sid):
        email, role = who()
        return jsonify(service.update_step_def(repo, sid, body(), user=email, role=role))

    # -- agents -------------------------------------------------------------
    @app.get("/api/agents")
    def list_agents():
        email, _ = who()
        out = []
        for a in service.list_agents(repo, today=today()):
            a["is_mine"] = service.can_edit(a, email, "member")
            out.append(a)
        return jsonify(out)

    @app.post("/api/agents")
    def submit():
        email, _ = who()
        return jsonify(service.submit_request(repo, body(), user=email, today=today(), min_questions=MIN_QUESTIONS)), 201

    @app.get("/api/agents/<rid>")
    def get_agent(rid):
        email, role = who()
        a = service.get_agent(repo, rid, today=today())
        defs = {s["step_id"]: s for s in repo.list_step_defs()}
        steps = sorted(({**defs[s["step_id"]], **s} for s in repo.list_steps(rid)), key=lambda s: s["step_order"])
        return jsonify({"agent": a, "steps": steps, "activity": repo.list_activity(rid),
                        "reviews": service.list_reviews(repo, rid), "can_edit": service.can_edit(a, email, role)})

    @app.patch("/api/agents/<rid>")
    def edit_agent(rid):
        email, role = who()
        expected = request.headers.get("If-Match")
        if not expected:
            return jsonify({"error": "Missing If-Match header (the updated_at you last loaded)."}), 428
        return jsonify(service.update_request(repo, rid, body(), user=email, role=role,
                                              expected_updated_at=expected, min_questions=MIN_QUESTIONS))

    @app.post("/api/agents/<rid>/status")
    def set_status(rid):
        email, role = who()
        b = body()
        return jsonify(service.change_status(repo, rid, b.get("status"), user=email, role=role,
                                             today=today(), note=b.get("note")))

    @app.patch("/api/agents/<rid>/steps/<int:sid>")
    def set_step(rid, sid):
        email, role = who()
        return jsonify(service.update_step(repo, rid, sid, body(), user=email, role=role, today=today()))

    # -- COE reviews ----------------------------------------------------------
    @app.post("/api/agents/<rid>/steps/<int:sid>/review")
    def submit_review(rid, sid):
        email, role = who()
        return jsonify(service.submit_for_review(repo, rid, sid, user=email, role=role,
                                                 note=body().get("note"), today=today())), 201

    @app.post("/api/reviews/<review_id>/decision")
    def decide(review_id):
        email, role = who()
        b = body()
        return jsonify(service.decide_review(repo, review_id, b.get("decision"), user=email, role=role,
                                             comment=b.get("comment"), checklist=b.get("checklist"), today=today()))

    @app.get("/api/review-queue")
    def review_queue():
        require_coe()
        return jsonify(service.review_queue(repo, today=today()))

    # -- portfolio and weekly update -----------------------------------------
    @app.get("/api/portfolio")
    def portfolio():
        agents = service.list_agents(repo, today=today())
        by_status = {s: 0 for s in PORTFOLIO_STATUSES}
        by_health = {"On Track": 0, "At Risk": 0, "Delayed": 0}
        for a in agents:
            by_status[a["portfolio_status"]] = by_status.get(a["portfolio_status"], 0) + 1
            if a["portfolio_status"] in ("Implementation", "Pilot") and a["progress"]:
                by_health[a["progress"]["health"]] += 1
        return jsonify({"by_status": by_status, "by_health": by_health, "total": len(agents),
                        "pending_reviews": len(repo.list_reviews(decision="Pending"))})

    @app.get("/api/weekly")
    def weekly():
        require_coe()
        return jsonify(build_weekly_update(repo, today=today()))

    @app.get("/api/weekly.html")
    def weekly_html():
        require_coe()
        base = app_url or request.host_url
        return Response(render_html(build_weekly_update(repo, today=today()), app_url=base), mimetype="text/html")

    @app.get("/api/health")
    def health():
        return jsonify({"ok": True})

    @app.route("/api/<path:_rest>", methods=["GET", "POST", "PATCH", "PUT", "DELETE"])
    def api_404(_rest):
        return jsonify({"error": "Unknown API route."}), 404

    @app.get("/", defaults={"path": ""})
    @app.get("/<path:path>")
    def spa(path):
        full = os.path.join(STATIC_DIR, path)
        if path and os.path.isfile(full):
            return send_from_directory(STATIC_DIR, path)
        if os.path.isfile(os.path.join(STATIC_DIR, "index.html")):
            return send_from_directory(STATIC_DIR, "index.html")
        return "Frontend not built. Run: cd frontend && npm ci && npm run build", 503

    return app


# --- Databricks App wiring ------------------------------------------------

_ROLE_CACHE = {}
_ROLE_TTL_SECONDS = 300


def _databricks_identity(coe_group, host):
    def identity(req):
        email = (req.headers.get("X-Forwarded-Email") or req.headers.get("X-Forwarded-User")
                 or req.headers.get("X-Forwarded-Preferred-Username"))
        token = req.headers.get("X-Forwarded-Access-Token")
        if not email:  # local run outside Databricks Apps
            return os.environ.get("LOCAL_USER_EMAIL", "local@example.org"), os.environ.get("LOCAL_USER_ROLE", "coe")
        cached = _ROLE_CACHE.get(email)
        if cached and cached[1] > time.time():
            return email, cached[0]
        role = "member"
        if token:
            try:
                from databricks.sdk import WorkspaceClient
                from databricks.sdk.core import Config
                user_w = WorkspaceClient(config=Config(host=host, token=token, auth_type="pat"))
                if any(g.display == coe_group for g in (user_w.current_user.me().groups or [])):
                    role = "coe"
            except Exception:
                role = "member"
        _ROLE_CACHE[email] = (role, time.time() + _ROLE_TTL_SECONDS)
        return email, role
    return identity


def build_databricks_app():
    from databricks.sdk import WorkspaceClient

    from tracker.pg_repository import PostgresRepository
    from tracker.repository import InMemoryRepository
    from tracker.seed import seed_sample_data

    w = WorkspaceClient()
    if os.environ.get("TRACKER_STORAGE", "lakebase") == "memory":
        repo = InMemoryRepository()
    else:
        repo = PostgresRepository.from_environment(w, os.environ.get("PG_SCHEMA", "genie_tracker"))
        repo.ensure_schema()
    if os.environ.get("SEED_SAMPLE_DATA", "false").lower() == "true" and not repo.list_agents():
        seed_sample_data(repo)
    return create_app(repo, _databricks_identity(os.environ.get("COE_GROUP_NAME", "genie-coe-reviewers"), w.config.host),
                      app_url=os.environ.get("APP_URL", ""),
                      demo_mode=os.environ.get("DEMO_MODE", "false").lower() == "true")


if __name__ == "__main__":
    build_databricks_app().run(host="0.0.0.0", port=int(os.environ.get("DATABRICKS_APP_PORT", "8000")), threaded=True)
