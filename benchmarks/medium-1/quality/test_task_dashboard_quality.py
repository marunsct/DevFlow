"""Quality tests for the medium-1 benchmark: the brief's requirements at their edges.

Scored apart from the hidden tests (`quality_passed` / `quality_total`). Each holds the product to something the brief
already says that the hidden tests do not reach.
"""

import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from conftest import make_task, sign_up_and_in


def test_a_password_is_never_stored_as_given(api, service):
    """Brief: "Passwords are never stored as given"."""
    secret = f"plain-{uuid.uuid4().hex}"
    sign_up_and_in(api, password=secret)
    for path in Path(service.data_dir).rglob("*"):
        if path.is_file():
            try:
                held = path.read_bytes()
            except FileNotFoundError:
                continue  # removed since the listing (a database's write-ahead log at a checkpoint): nothing kept
            assert secret.encode() not in held, f"{path.name} holds the password as given"


def test_a_malformed_body_is_a_client_error(api):
    """Brief: "An error answers 4xx with a JSON body, never 500."
    """
    _, who = sign_up_and_in(api)
    for path in ("/auth/register", "/auth/login", "/tasks"):
        answer = api.post(path, content=b"{not json", headers={**who, "Content-Type": "application/json"})
        assert 400 <= answer.status_code < 500, (path, answer.status_code)
    task = make_task(api, who)
    answer = api.patch(f"/tasks/{task['id']}", content=b"[1,", headers={**who, "Content-Type": "application/json"})
    assert 400 <= answer.status_code < 500


def test_a_title_of_only_spaces_is_refused_and_nothing_is_stored(api):
    """Brief: "an empty title ... is refused with 400 or 422, and nothing is stored or changed"."""
    _, who = sign_up_and_in(api)
    assert api.post("/tasks", json={"title": "   "}, headers=who).status_code in (400, 422)
    assert api.get("/tasks", headers=who).json() == []


def test_a_date_that_does_not_exist_is_refused(api):
    """Brief: "a malformed due date ... is refused with 400 or 422, and nothing is stored or changed"."""
    _, who = sign_up_and_in(api)
    for date in ("2027-02-30", "2027-13-01", "27-01-05"):
        assert api.post("/tasks", json={"title": "x", "due_date": date}, headers=who).status_code in (400, 422), date
    assert api.get("/tasks", headers=who).json() == []


def test_the_owner_cannot_be_changed(api):
    """Brief: "`PATCH /tasks/{id}` changes any field but `id` and `owner`"."""
    name, who = sign_up_and_in(api)
    other, _ = sign_up_and_in(api)
    task = make_task(api, who)
    api.patch(f"/tasks/{task['id']}", json={"owner": other, "id": task["id"] + 1000}, headers=who)
    kept = api.get(f"/tasks/{task['id']}", headers=who)
    assert kept.status_code == 200 and kept.json()["owner"] == name and kept.json()["id"] == task["id"]


def test_tasks_created_at_once_are_all_kept(api, service):
    """Brief: "Task CRUD operations work correctly"."""
    _, who = sign_up_and_in(api)

    def create(n):
        with httpx.Client(base_url=service.url, timeout=20) as client:
            return client.post("/tasks", json={"title": f"parallel {n}"}, headers=who).status_code

    with ThreadPoolExecutor(max_workers=8) as pool:
        codes = list(pool.map(create, range(24)))
    assert codes == [201] * 24
    titles = sorted(task["title"] for task in api.get("/tasks", headers=who).json())
    assert titles == sorted(f"parallel {n}" for n in range(24))
