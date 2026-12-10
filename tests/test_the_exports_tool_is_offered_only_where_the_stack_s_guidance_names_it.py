"""The installed-exports tool is in a writer's tools only where the stack's guidance names it (Fable review 2026-12-10, D1).

Measured over 15 runs: `module_exports` was offered in 919 requests and called in none, its schema carried by every one
of them. One stack's guidance tells the writers to check a package's exports with it; there it stays offered.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from app.stacks import contract, pack_named
from tests.a_role_agent import Scripted, Stopped


@pytest.fixture
def tools_on(monkeypatch, tmp_path):
    for name, value in {
        "PACKAGE_EXPORTS_NAMED": "on", "SWITCH_OVERRIDES_FROM_SETTINGS": "off", "DATA_DIR": str(tmp_path / "data"),
    }.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr("app.plugins.middleware.get_plugin_instructions", lambda keys, role: "")
    monkeypatch.setattr("app.models.model_pin.current_run_id", lambda: "run-exports-tool")


def _offered(role: str, root: Path, **options) -> list[str]:
    from app.agents.specialists import create_specialist_agent

    model = Scripted(replies=[], requests=[], offered=[])
    agent = create_specialist_agent(role, model=model, repo_root=str(root), **options)
    try:
        agent.invoke({"messages": [{"role": "user", "content": "go"}]}, {"configurable": {"thread_id": "t"}})
    except Stopped:
        pass
    return model.offered[0]


def _set_up_with(tmp_path: Path, pack: str) -> Path:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    contract.write(workspace, pack_named(pack), "svc", "Svc", "svc")
    return workspace


@pytest.mark.parametrize("role, options", [("backend", {}), ("testing", {}), ("backend", {"fixing": True})])
def test_a_writer_on_a_stack_whose_guidance_never_names_it_is_not_offered_it(tools_on, tmp_path, role, options):
    assert "module_exports" not in _offered(role, _set_up_with(tmp_path, "python-http-api"), **options)


@pytest.mark.parametrize("role, options", [("backend", {}), ("backend", {"fixing": True})])
def test_a_writer_on_a_stack_whose_guidance_names_it_is_offered_it(tools_on, tmp_path, role, options):
    assert "module_exports" in _offered(role, _set_up_with(tmp_path, "node-hono-native-api"), **options)
