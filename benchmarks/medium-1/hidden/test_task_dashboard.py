"""Hidden acceptance tests for the medium-1 benchmark (a team task dashboard), written from brief.md only."""

import uuid
from datetime import datetime, timedelta, timezone

from conftest import log_in, make_task, register, sign_up_and_in

PRIORITIES = ("low", "medium", "high", "urgent")
STATUSES = ("todo", "in_progress", "done")


def _day(offset):
    return (datetime.now(timezone.utc).date() + timedelta(days=offset)).isoformat()


def _ids(response):
    assert response.status_code == 200, response.text
    return [task["id"] for task in response.json()]


def test_registers_and_refuses_a_taken_or_empty_name(api):
    """Brief: "`POST /auth/register` with `{"username", "password"}` answers 201 with `{"username"}`, 409 when the
    username is taken, or 400/422 when either is missing or empty."""
    name = f"user{uuid.uuid4().hex[:8]}"
    first = api.post("/auth/register", json={"username": name, "password": "pw-one-123"})
    assert first.status_code == 201 and first.json()["username"] == name
    assert api.post("/auth/register", json={"username": name, "password": "other-pw-1"}).status_code == 409
    assert api.post("/auth/register", json={"username": "", "password": "pw-one-123"}).status_code in (400, 422)
    assert api.post("/auth/register", json={"username": f"x{name}"}).status_code in (400, 422)


def test_logs_in_only_with_the_right_password(api):
    """Brief: "`POST /auth/login` answers 200 with `{"access_token", "refresh_token"}`, or 401 when they do not match
    an account."""
    name = register(api, password="right-pass-1")
    assert api.post("/auth/login", json={"username": name, "password": "wrong-pass"}).status_code == 401
    assert api.post("/auth/login", json={"username": f"no{name}", "password": "right-pass-1"}).status_code == 401
    tokens = log_in(api, name, "right-pass-1")
    assert isinstance(tokens["access_token"], str) and tokens["access_token"]
    assert isinstance(tokens["refresh_token"], str) and tokens["refresh_token"]


def test_a_refresh_token_gives_a_new_access_token_that_works(api):
    """Brief: "`POST /auth/refresh` with `{"refresh_token"}` answers 200 with a new `access_token`, or 401."""
    tokens = log_in(api, register(api))
    refreshed = api.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 200, refreshed.text
    fresh = {"Authorization": f"Bearer {refreshed.json()['access_token']}"}
    assert api.get("/tasks", headers=fresh).status_code == 200
    assert api.post("/auth/refresh", json={"refresh_token": "not-a-refresh-token"}).status_code == 401


def test_logging_out_retires_the_refresh_token(api):
    """Brief: "`POST /auth/logout` with `{"refresh_token"}` answers 204, and that refresh token is refused from then
    on."""
    tokens = log_in(api, register(api))
    access = {"Authorization": f"Bearer {tokens['access_token']}"}
    out = api.post("/auth/logout", json={"refresh_token": tokens["refresh_token"]}, headers=access)
    assert out.status_code == 204, out.text
    assert api.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]}).status_code == 401


def test_task_requests_need_a_valid_token(api):
    """Brief: "Every `/tasks`, `/reminders` and `/stats` request sends `Authorization: Bearer <access_token>`; without
    a valid one it answers 401."
    """
    for path in ("/tasks", "/reminders", "/stats"):
        assert api.get(path).status_code == 401
        assert api.get(path, headers={"Authorization": "Bearer not-a-token"}).status_code == 401
    assert api.post("/tasks", json={"title": "x"}).status_code == 401
    assert api.get("/health").status_code == 200


def test_a_new_task_starts_todo_at_medium_priority(api):
    """Brief: "`POST /tasks` answers 201 with the task; only `title` is required, status starts `todo` and priority
    `medium`."
    """
    name, who = sign_up_and_in(api)
    task = make_task(api, who, title="Write the report")
    assert isinstance(task["id"], int) and task["title"] == "Write the report"
    assert task["status"] == "todo" and task["priority"] == "medium"
    assert task["owner"] == name and task["assignee"] is None
    assert task["due_date"] is None and task["tags"] == []


def test_every_priority_and_status_is_kept(api):
    """Brief: "status is `todo`, `in_progress` or `done`; priority is `low`, `medium`, `high` or `urgent`"."""
    _, who = sign_up_and_in(api)
    for priority in PRIORITIES:
        task = make_task(api, who, priority=priority, due_date=_day(3), category="ops", tags=["a", "b"])
        assert task["priority"] == priority and task["due_date"] == _day(3)
        assert task["category"] == "ops" and sorted(task["tags"]) == ["a", "b"]
    for status in STATUSES:
        changed = api.patch(f"/tasks/{task['id']}", json={"status": status}, headers=who)
        assert changed.status_code == 200 and changed.json()["status"] == status
        assert api.get(f"/tasks/{task['id']}", headers=who).json()["status"] == status


def test_bad_values_are_refused_and_nothing_is_stored_or_changed(api):
    """Brief: "On create or change, an empty title, a status or priority outside its list, a malformed due date or an
    assignee with no account is refused with 400 or 422, and nothing is stored or changed."
    """
    _, who = sign_up_and_in(api)
    task = make_task(api, who, title="keep me", priority="high")
    bad = [{"title": ""}, {"priority": "critical"}, {"status": "blocked"}, {"due_date": "next friday"},
           {"assignee": f"ghost{uuid.uuid4().hex[:6]}"}]
    for change in bad:
        assert api.post("/tasks", json={"title": "x", **change}, headers=who).status_code in (400, 422), change
        assert api.patch(f"/tasks/{task['id']}", json=change, headers=who).status_code in (400, 422), change
    assert _ids(api.get("/tasks", headers=who)) == [task["id"]]
    kept = api.get(f"/tasks/{task['id']}", headers=who).json()
    assert kept["title"] == "keep me" and kept["priority"] == "high" and kept["status"] == "todo"
    assert kept["due_date"] is None and kept["assignee"] is None


def test_updates_and_deletes_a_task(api):
    """Brief: "`GET /tasks/{id}` answers the task, `PATCH /tasks/{id}` changes any field but `id` and `owner` and
    answers the task, `DELETE /tasks/{id}` answers 204."
    """
    _, who = sign_up_and_in(api)
    task = make_task(api, who, title="draft")
    changed = api.patch(f"/tasks/{task['id']}", json={"title": "final", "priority": "urgent", "tags": ["x"],
                                                      "description": "the details"}, headers=who)
    assert changed.status_code == 200, changed.text
    got = api.get(f"/tasks/{task['id']}", headers=who)
    assert got.status_code == 200
    for field, value in (("title", "final"), ("priority", "urgent"), ("tags", ["x"]), ("description", "the details")):
        assert changed.json()[field] == value and got.json()[field] == value
    assert api.delete(f"/tasks/{task['id']}", headers=who).status_code == 204
    assert api.get(f"/tasks/{task['id']}", headers=who).status_code == 404
    assert task["id"] not in _ids(api.get("/tasks", headers=who))


def test_an_assigned_task_is_shared_with_its_assignee_only(api):
    """Brief: "A task is visible only to its owner and its assignee. Both may change it; only the owner may delete it
    (the assignee gets 403). To anyone else it answers 404."
    """
    _, owner = sign_up_and_in(api)
    mate_name, mate = sign_up_and_in(api)
    _, stranger = sign_up_and_in(api)
    task = make_task(api, owner, title="shared", assignee=mate_name)
    assert task["assignee"] == mate_name
    assert task["id"] in _ids(api.get("/tasks", headers=mate))
    assert task["id"] not in _ids(api.get("/tasks", headers=stranger))
    assert api.get(f"/tasks/{task['id']}", headers=stranger).status_code == 404
    assert api.patch(f"/tasks/{task['id']}", json={"status": "done"}, headers=stranger).status_code == 404
    assert api.delete(f"/tasks/{task['id']}", headers=stranger).status_code == 404
    assert api.patch(f"/tasks/{task['id']}", json={"status": "in_progress"}, headers=mate).status_code == 200
    assert api.delete(f"/tasks/{task['id']}", headers=mate).status_code == 403
    assert api.get(f"/tasks/{task['id']}", headers=owner).json()["status"] == "in_progress"


def test_filters_combine(api):
    """Brief: "The query parameters `status`, `priority`, `category`, `tag`, `assignee`, `due_before` (due on or before
    that date) and `q` (in the title or description, ignoring case) filter it, all together."
    """
    _, who = sign_up_and_in(api)
    mate_name, _ = sign_up_and_in(api)
    hit = make_task(api, who, priority="high", category="work", tags=["red"], assignee=mate_name, due_date=_day(5))
    make_task(api, who, priority="low", category="work", tags=["red"], assignee=mate_name, due_date=_day(5))
    make_task(api, who, priority="high", category="home", tags=["red"], assignee=mate_name, due_date=_day(5))
    make_task(api, who, priority="high", category="work", tags=["blue"], assignee=mate_name, due_date=_day(5))
    make_task(api, who, priority="high", category="work", tags=["red"], due_date=_day(5))
    make_task(api, who, priority="high", category="work", tags=["red"], assignee=mate_name, due_date=_day(9))
    query = {"priority": "high", "category": "work", "tag": "red", "assignee": mate_name, "due_before": _day(6),
             "status": "todo"}
    assert _ids(api.get("/tasks", params=query, headers=who)) == [hit["id"]]
    api.patch(f"/tasks/{hit['id']}", json={"status": "done"}, headers=who)
    assert _ids(api.get("/tasks", params=query, headers=who)) == []
    assert _ids(api.get("/tasks", params={**query, "status": "done"}, headers=who)) == [hit["id"]]


def test_search_finds_words_in_the_title_or_description_ignoring_case(api):
    """Brief: "`q` (in the title or description, ignoring case)"."""
    _, who = sign_up_and_in(api)
    word = uuid.uuid4().hex[:8]
    in_title = make_task(api, who, title=f"Call {word.upper()} today")
    in_text = make_task(api, who, title="Something", description=f"about {word} and more")
    make_task(api, who, title="Unrelated", description="nothing here")
    assert sorted(_ids(api.get("/tasks", params={"q": word}, headers=who))) == sorted([in_title["id"], in_text["id"]])


def test_reminders_list_what_is_due_and_not_done_earliest_first(api):
    """Brief: "`GET /reminders` lists your visible tasks that are not done and are due today (UTC) or earlier, earliest
    due first."
    """
    _, who = sign_up_and_in(api)
    later = make_task(api, who, due_date=_day(-1))
    earlier = make_task(api, who, due_date=_day(-4))
    done = make_task(api, who, due_date=_day(-2))
    api.patch(f"/tasks/{done['id']}", json={"status": "done"}, headers=who)
    make_task(api, who, due_date=_day(6))
    make_task(api, who)
    assert _ids(api.get("/reminders", headers=who)) == [earlier["id"], later["id"]]


def test_stats_count_the_visible_tasks(api):
    """Brief: "`GET /stats` answers `{"total", "by_status", "by_priority", "overdue"}` over your visible tasks: a count
    per status and per priority with every one present, and `overdue` the tasks not done that were due before
    today."""
    _, who = sign_up_and_in(api)
    make_task(api, who, priority="urgent", due_date=_day(-3))
    make_task(api, who, priority="urgent", due_date=_day(-1))
    done = make_task(api, who, priority="low", due_date=_day(-2))
    api.patch(f"/tasks/{done['id']}", json={"status": "done"}, headers=who)
    make_task(api, who, priority="low", due_date=_day(4))
    stats = api.get("/stats", headers=who)
    assert stats.status_code == 200, stats.text
    body = stats.json()
    assert body["total"] == 4 and body["overdue"] == 2
    assert {key: body["by_status"].get(key) for key in STATUSES} == {"todo": 3, "in_progress": 0, "done": 1}
    assert {key: body["by_priority"].get(key) for key in PRIORITIES} == {"low": 2, "medium": 0, "high": 0, "urgent": 2}


def test_the_api_is_documented_with_openapi(api):
    """Brief: "`GET /openapi.json` is the OpenAPI document"."""
    doc = api.get("/openapi.json")
    assert doc.status_code == 200
    body = doc.json()
    assert str(body.get("openapi", "")).startswith("3") or str(body.get("swagger", "")).startswith("2")
    assert any(path.startswith("/tasks") for path in body.get("paths", {}))


def test_the_web_ui_is_served_at_the_root(api):
    """Brief: "`GET /` serves the web UI"."""
    page = api.get("/", follow_redirects=True)
    assert page.status_code == 200
    assert "text/html" in page.headers.get("content-type", "")
    assert "<html" in page.text.lower() or "<!doctype html" in page.text.lower()


def test_accounts_and_tasks_survive_a_restart(api, service):
    """Brief: "Accounts and tasks survive a restart."
    """
    name, who = sign_up_and_in(api)
    task = make_task(api, who, title="persist me", priority="urgent", tags=["kept"])
    service.restart()
    again = {"Authorization": f"Bearer {log_in(api, name)['access_token']}"}
    kept = api.get(f"/tasks/{task['id']}", headers=again)
    assert kept.status_code == 200
    assert kept.json()["title"] == "persist me" and kept.json()["priority"] == "urgent" and kept.json()["tags"] == ["kept"]
