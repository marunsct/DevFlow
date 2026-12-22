"""A newly added person gets a tenant of their own, not the administrator's (plan U3, deep review 2026-12-22 §8).

Found in the deep review: every user added from the UI or the command line joined the administrator's tenant, so a
new person saw, started, stopped and previewed every run of the deployment's owner, and their runs' workspaces sat in
the owner's folder. What must hold: an added person's tenant is new and theirs (so their workspaces get a root of
their own, `<root>/<tenant>/`); one asked to share the administrator's runs joins that tenant; the administrator, who
sees every tenant's runs, still lists and disables them; people already there keep their tenant.
"""
from __future__ import annotations

import uuid

from app.server.auth import get_user
from app.server.workspaces import allocate_workspace, tenant_segment


def _name() -> str:
    return f"u{uuid.uuid4().hex[:8]}"


def test_a_person_added_from_the_ui_gets_a_tenant_and_a_workspace_root_of_their_own(client, tmp_path, monkeypatch):
    name = _name()

    added = client.post("/api/users", json={"username": name, "role": "operator"})

    assert added.status_code == 201
    tenant = get_user(name).tenant_id
    assert tenant and tenant != "default"
    monkeypatch.setenv("WORKFLOW_WORKSPACE_ROOT", str(tmp_path))
    theirs = allocate_workspace("run-a", None, tenant)
    owners = allocate_workspace("run-b", None, "default")
    assert theirs.parent != owners.parent and theirs.parent.name == tenant_segment(tenant)


def test_two_people_added_alike_never_share_a_tenant(client):
    first, second = _name(), _name()
    client.post("/api/users", json={"username": first})
    client.post("/api/users", json={"username": second})

    assert get_user(first).tenant_id != get_user(second).tenant_id


def test_a_person_asked_to_share_the_administrator_s_runs_joins_that_tenant(client):
    name = _name()

    assert client.post("/api/users", json={"username": name, "same_tenant": True}).status_code == 201

    assert get_user(name).tenant_id == "default"


def test_the_administrator_still_lists_and_disables_a_person_in_another_tenant(client):
    name = _name()
    client.post("/api/users", json={"username": name, "role": "viewer"})

    listed = {person["username"]: person for person in client.get("/api/users").json()}
    assert listed[name]["role"] == "viewer" and listed[name]["tenant"] == get_user(name).tenant_id
    assert client.patch(f"/api/users/{name}", json={"disabled": True}).status_code == 200
    assert get_user(name).disabled is True


def test_a_person_made_on_the_command_line_gets_a_tenant_of_their_own_unless_one_is_named(setup_db):
    from app.server.manage import main

    own, named = _name(), _name()
    assert main(["create-user", own, "--password", "a-long-password-1"]) == 0
    assert main(["create-user", named, "--password", "a-long-password-1", "--tenant", "default"]) == 0

    assert get_user(own).tenant_id not in ("", "default")
    assert get_user(named).tenant_id == "default"
