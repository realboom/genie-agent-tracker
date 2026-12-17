# Genie Agent Tracker

A Databricks App for taking in Genie Agent requests and tracking each one through a Genie Center of
Excellence (COE) lifecycle, from intake to production. It replaces the usual intake form + ticket-per-step +
hand-written weekly status email with one app on Databricks, backed by Lakebase (managed Postgres).

---

## Disclaimer

This is **not an official Databricks product or supported solution**. It is shared as-is for reference,
with **no warranty, support, or SLA** from Databricks or the authors. Before using it with real data, do
your own security, compliance, and operational review.

---

## What it does

| Screen | What you can do |
|---|---|
| **Portfolio** | See every request by status (New Demand, Ready to Implement, Implementation, Pilot, In Production, Deferred) and in-flight health (On Track, At Risk, Delayed). Filter, search, and open any agent. |
| **New Request** | Submit an intake form: requestor, business ownership, audience, use case, operational readiness, data and semantic alignment, and risk and compliance. |
| **Agent detail** | Work the 9-step lifecycle (status, owner, due date, notes), edit the intake, manage the team (PM, champion, executive sponsor, COE advisor), submit COE gates for review, see the activity log. |
| **Review Queue** (COE) | Gate reviews waiting for a decision, new requests to triage, agents without a COE advisor, agents at risk. |
| **Weekly Update** (COE) | Generates the weekly status email from the tracker data. One click copies it, formatted, for email. |
| **Guide** | Glossary of roles, statuses, steps and rules (editable by the COE). |

### The lifecycle

1. Complete Pre-Training Material
2. Schedule Training
3. Complete Discovery App & Develop Prototype Genie Agent
4. Build / Finalize Gold Data Sources / Metric Views
5. Initial COE Review (Prototype Readiness): **COE gate**
6. Genie Agent Access & Security Provisioning
7. Pilot Genie Agent Phase 1 (4 to 6 testers, weekly feedback)
8. Pilot Genie Agent Phase 2 (about a two-week soft go-live)
9. Go Live: **COE gate**

The steps live in the `lifecycle_steps` table, so the COE can rename or reword them in the app without code
changes. Defaults are in `app/tracker/lifecycle.py`.

### Rules

- **Business owner is a hard gate.** A request can't be submitted without a named business owner who commits to writing benchmarks and validating accuracy.
- **Intake needs at least 10 real business questions** (configurable with `min_intake_questions`).
- **Health:** a step is overdue when it's incomplete and past its due date. 0 overdue steps = On Track, 1 = At Risk, 2 or more = Delayed.
- **Current step** is the first incomplete step in lifecycle order. Steps can finish out of order.
- **Percent complete** = completed steps / total steps.
- **COE gates** are completed through a review: the team submits the step, a COE member approves (with a checklist) or sends it back.
- **Decisions needed** in the weekly update: if an overdue step is a COE gate, the update asks for COE review clearance; otherwise it asks whether to keep or re-baseline the target date.

### Who can do what

| Action | Who |
|---|---|
| View everything, submit a request | Anyone with CAN USE on the app (`app_users_group`) |
| Edit a request and update its steps | The requester, PM, business owner, COE advisor (matched by email), or the COE |
| Change portfolio status, assign the COE advisor, decide gate reviews, edit steps and glossary | Members of the COE group (`coe_group`) |

Edits use optimistic locking: if two people edit the same request, the second save gets a "someone else
changed this" message instead of silently overwriting.

---

## Architecture

```
 Browser (React + MUI, built into app/static)
        │  HTTPS, Databricks Apps SSO
        ▼
 Databricks App (Flask, app/app.py)
   ├─ identity: X-Forwarded-Email header
   ├─ role: the user's own groups, read with their on-behalf-of token (cached 5 minutes)
   └─ storage: app service principal ──► Lakebase Postgres (bound app resource)
                                           schema genie_tracker
                                           ├─ genie_agents      (one row per request)
                                           ├─ lifecycle_steps   (reference: the 9 steps)
                                           ├─ agent_steps       (one row per request per step)
                                           ├─ gate_reviews      (COE gate submissions and decisions)
                                           ├─ agent_activity    (audit log)
                                           ├─ glossary_terms    (Guide page)
                                           └─ v_agent_step_status (view: one row per agent per step, for reporting)
```

- The bundle creates a Lakebase Autoscaling project and binds it to the app. Databricks Apps injects
  `PGHOST` / `PGPORT` / `PGDATABASE` / `PGUSER` and gives the app's service principal a Postgres role.
- The password is a short-lived OAuth token (`w.postgres.generate_database_credential`), minted for each new
  pooled connection. Pooled connections are checked before use, so the app recovers after Lakebase scales
  to zero.
- The app creates its schema, tables, keys, comments, and reference data on first start. All SQL is
  parameterized; table and column names come only from the fixed spec in `app/tracker/schema.py`.

---

## Deploy

Requirements: a workspace with Databricks Apps and Lakebase, and the Databricks CLI (tested with v1.28),
logged in: `databricks auth login --profile <profile>`.

1. **Create the COE group** in the workspace (default name `genie-coe-reviewers`) and add the reviewers.
   The bundle grants it CAN USE on the app, so it must exist before you deploy.
2. **Deploy and start** (always through the bundle: the app's settings live in `resources/app.yml`, so a
   plain `databricks apps deploy` of the source folder starts the app without them):

   ```bash
   databricks bundle deploy -t demo -p <profile>     # sample data + "View as" persona switcher
   databricks bundle run tracker -t demo -p <profile>
   ```

   For a real rollout use `-t prod` (no sample data, no persona switcher).

The first start takes 30 to 60 seconds while the app creates its tables and loads any sample data.

### Use an existing Lakebase project

`demo` and `prod` create their own Lakebase project. If your Lakebase projects are created and governed
somewhere else (for example a central Lakebase repo), use the `existing_lakebase` target: it creates only
the app and binds it to the project you name.

1. **Create the app first** if the Lakebase project's permissions need the app's service principal
   (the SP exists as soon as the app does):

   ```bash
   databricks apps create <app_name> --no-compute --no-wait -p <profile>
   databricks apps get <app_name> -p <profile>          # service_principal_client_id
   ```

   Give that service principal `CAN_MANAGE` on the project (and, if your process applies Postgres
   grants, CONNECT + CREATE on `databricks_postgres`).
2. **Bind the existing app** to the bundle, once, so the deploy updates it instead of failing with
   "already exists" (the service principal stays the same):

   ```bash
   databricks bundle deployment bind tracker <app_name> -t existing_lakebase -p <profile> \
     --var app_name=<app_name> --var lakebase_project_id=<project>
   ```

3. **Deploy and start** with the same variables every time:

   ```bash
   databricks bundle deploy -t existing_lakebase -p <profile> \
     --var app_name=<app_name> --var lakebase_project_id=<project> --var coe_group=<group>
   databricks bundle run tracker -t existing_lakebase -p <profile> \
     --var app_name=<app_name> --var lakebase_project_id=<project> --var coe_group=<group>
   ```

   To avoid repeating them, put them in `.databricks/bundle/existing_lakebase/variable-overrides.json`
   (not committed), for example
   `{"app_name": "<app_name>", "lakebase_project_id": "<project>", "coe_group": "<group>"}`.

The deployer needs `CAN_MANAGE` on the Lakebase project (binding the database to the app grants the app's
service principal its Postgres role). `existing_lakebase` loads sample data by default; set
`seed_sample_data` to `"false"` for real use.

### Targets and variables

| Variable | demo | prod | existing_lakebase | What it does |
|---|---|---|---|---|
| `seed_sample_data` | `true` | `false` | `true` | Loads 9 synthetic sample agents, only when the tracker is empty |
| `demo_mode` | `true` | `false` | `false` | "View as" persona switcher. **Never in a real rollout: any user could act as the COE.** |
| `app_name` | `genie-agent-tracker` | same | same | App name |
| `lakebase_project_id` | `genie-agent-tracker` | same | **set it** | Lakebase project: created by demo/prod; must already exist for existing_lakebase |
| `lakebase_min_cu` / `lakebase_max_cu` | `0.5` / `2` | same | not used | Autoscaling range of the project demo/prod create |
| `pg_schema` | `genie_tracker` | same | same | Postgres schema for the tables |
| `coe_group` | `genie-coe-reviewers` | same | same | Workspace group whose members are the COE |
| `app_users_group` | `users` | same | same | Group that can open the app |
| `min_intake_questions` | `10` | same | same | Minimum example business questions on the intake form |

Override any of them with `--var name=value`, or in a new target in `databricks.yml`.

### Removing the sample data

Every sample row's status note starts with `[Sample]`. Connect to the Lakebase database as the project owner
(for example `databricks psql --project genie-agent-tracker -p <profile>`) and run:

```sql
SET search_path = genie_tracker;
DELETE FROM agent_activity WHERE request_id IN (SELECT request_id FROM genie_agents WHERE status_note LIKE '[Sample]%');
DELETE FROM gate_reviews   WHERE request_id IN (SELECT request_id FROM genie_agents WHERE status_note LIKE '[Sample]%');
DELETE FROM agent_steps    WHERE request_id IN (SELECT request_id FROM genie_agents WHERE status_note LIKE '[Sample]%');
DELETE FROM genie_agents   WHERE status_note LIKE '[Sample]%';
```

Then deploy with `seed_sample_data` set to `false`.

---

## Run locally

```bash
python3 -m venv .venv && .venv/bin/pip install -r app/requirements.txt pytest
# in-memory storage with sample data, signed in as a COE member
cd app && TRACKER_STORAGE=memory SEED_SAMPLE_DATA=true LOCAL_USER_ROLE=coe LOCAL_USER_EMAIL=you@example.org \
  ../.venv/bin/python app.py
# open http://localhost:8000
```

Frontend development with hot reload (proxies `/api` to port 8000):

```bash
cd frontend && npm ci && npm run dev      # http://localhost:5173
npm run build                             # writes the production build to ../app/static
```

The built frontend is committed in `app/static`, so deploying needs no Node.

---

## Tests

```bash
.venv/bin/python -m pytest -q       # unit and API tests, no workspace needed
DATABRICKS_CONFIG_PROFILE=<profile> .venv/bin/python scripts/integration_check.py genie-agent-tracker
```

`integration_check.py` runs as you, in a throwaway schema in the tracker's Lakebase project, exercises the
full lifecycle against real Postgres, and drops the schema.

---

## Project structure

```
databricks.yml               bundle: variables, targets (demo, prod, existing_lakebase), the Lakebase project
resources/
  app.yml                    the app: Lakebase binding, start command, environment, permissions
app/
  app.py                     Flask app: API routes, identity and role, static frontend
  requirements.txt
  tracker/
    lifecycle.py             the 9 steps, statuses, and the progress and health rules
    intake.py                intake form spec (drives the form, validation, and columns)
    schema.py                Postgres DDL with comments and keys
    pg_repository.py         Lakebase storage (token-authenticated connection pool)
    repository.py            in-memory storage (tests and local runs)
    service.py               business rules: submit, edit, status, steps, reviews, permissions
    weekly.py                weekly update builder and email-ready HTML
    personas.py              "View as" switching
    glossary.py              Guide page terms
    seed.py                  synthetic sample portfolio (fictional names, marked [Sample])
  static/                    built frontend
frontend/                    React + TypeScript + MUI source (Vite)
tests/                       pytest suite
scripts/integration_check.py end-to-end check against a workspace
```

---

## Open items

- **Step names and descriptions** are a starting point; adjust them to your COE's process (in the app, or
  `app/tracker/lifecycle.py` for new deployments).
- **Notifications.** None yet (for example, a message to the COE when a request is submitted or a gate is
  ready for review).
