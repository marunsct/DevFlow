# medium-1: what it is for

A **medium** family in the **capability lane** (combined improvement plan 2026-12-22, item 6 and section 4's "sixth
slot"): it sets a baseline - does a medium run finish, and how many hidden tests does its product pass. Every small
family sits at or near full marks; this one is sized so that a full score is not expected yet.

**What it probes.** A whole product of the medium size: accounts with JWT access tokens, refresh and logout; task CRUD
with a closed set of statuses and priorities, due dates, categories and tags; sharing a task with an assignee (who may
change it but not delete it; anyone else gets 404); seven filters that combine; search in title or description
ignoring case; reminders (due today or earlier, not done, earliest first); statistics with every key present; an
OpenAPI document; a web UI served by the same service; persistence across a restart.

**Where it comes from.** `tests/brief_medium.md`, the medium brief the harness has been tried on by hand. That brief
names no interface, and the scorer can only run what a brief states, so this copy keeps its features, constraints and
acceptance criteria and adds:
- a `## Interface` section: `start.sh` started with `PORT` and `DATA_DIR` only, the routes, JSON fields and status
  codes the hidden tests use, `GET /openapi.json` and `GET /` for the UI;
- **two changes to what the original asked**, so a product can be scored from `start.sh` alone: "PostgreSQL database"
  became "PostgreSQL when a database URL is configured; with none, a database file under `DATA_DIR`", and "Docker
  containerization" became "A Dockerfile may be provided, but `start.sh` alone must run it";
- "served by the same service as the API" on the UI, "Passwords are never stored as given", and the reminders and
  statistics rules spelled out (the original said only "reminders" and "Analytics dashboard shows task statistics").

A run must be started from **this** `brief.md`: `tests/brief_medium.md` matches it at 0.43 (`brief_match.py`), so a run
started from the old brief is not scored here as its own.

**Left open on purpose:** the stack (the brief names FastAPI/Express and React/Vue; the tests reach only HTTP), the
token format and lifetime, error wording, the order of `GET /tasks` (no test reads it), whether `/auth/logout` also
wants the access token (the test sends it), what
the UI looks like (the one UI test asks only that `GET /` answers an HTML page; the hidden rig is pytest + httpx, so a
page that renders everything from a script passes it).

**How the tests reach the product** (`hidden/conftest.py`, the tasks-api pattern): `sh start.sh` with `PORT` and
`DATA_DIR`, waiting for `GET /health`, one service per session; the restart test stops and starts it on the same
port. Dates are relative to today (UTC) and never today itself, so a run near midnight cannot flip a test.

**Sets:** 17 hidden tests (`hidden/test_task_dashboard.py`), 6 quality tests (`quality/`, run with the hidden
conftest): password not stored as given, a malformed body is a 4xx, a title of only spaces, a date that does not
exist, the owner cannot be changed by PATCH, 24 tasks created at once all kept. No capability set.

**Proof (2026-12-22).** `reference/` is a standard-library Python service (SQLite under `DATA_DIR`, numbered
migrations, HS256 JWT signed with a secret it keeps under `DATA_DIR`, stored and revocable refresh tokens, one HTML
page). `python scripts/bench/rig_check.py medium-1 benchmarks/medium-1/reference`: 17/17 hidden, 6/6 quality. Each
broken copy in `mutants.json` (built with `scripts/bench/mutants.py`) fails exactly the hidden test it names and
nothing else: the assignee may delete; logout retires nothing; reminders keep done tasks in creation order; the tag
filter is ignored; overdue counts done tasks. An empty product passes none.
