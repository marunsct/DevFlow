"""What a timed-out command is told depends on what this workspace has.

Measured on one run. `npx playwright test` timed out and was answered
with "there is no browser to open a page with ... To check a page, read the
file and assert on its contents from a test". Seven minutes later
`npx playwright test --project=Desktop` ran 34 tests in the same sandbox, with
real passes and real failures.

The advice was not merely wrong about the environment. "Read the file and
assert on its contents from a test" describes the hand-built DOM that
`a_dom_built_by_hand` refuses - one part of the harness telling a stage to do
what another part stops it doing.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.tools.sandbox import _timeout_advice


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    (tmp_path / "app").mkdir()
    return tmp_path


def _manifest(where: Path, packages: dict, field: str = "devDependencies") -> None:
    import json

    (where / "package.json").write_text(json.dumps({"name": "p", field: packages}), encoding="utf-8")


def _as_written(where: Path, text: str) -> None:
    (where / "package.json").write_text(text, encoding="utf-8")


@pytest.mark.parametrize("arrange, browsers", [
    (lambda ws: _manifest(ws / "app", {"@playwright/test": "^1.40.0"}), True),
    (lambda ws: _manifest(ws / "app", {"playwright": "^1.40.0"}), True),
    (lambda ws: _manifest(ws / "app", {"playwright": "^1.40.0"}, field="dependencies"), True),
    # `npm test` from a subdirectory of a project that installed it.
    (lambda ws: _manifest(ws, {"@playwright/test": "^1.40.0"}), True),
    (lambda ws: _manifest(ws / "app", {"eslint": "^9.0.0"}), False),
    (lambda ws: _as_written(ws / "app", "{not json"), False),
    (lambda ws: None, False),
], ids=["playwright test", "playwright", "a runtime dependency", "a manifest above the working directory",
        "no browser runner", "an unreadable manifest", "no manifest"])
def test_only_a_workspace_with_a_browser_runner_is_told_browsers_work(workspace: Path, arrange, browsers) -> None:
    arrange(workspace)

    assert ("--project=" in _timeout_advice(str(workspace), "app")) is browsers


def test_the_browser_advice_names_what_to_try_and_not_what_the_harness_refuses(workspace: Path) -> None:
    _manifest(workspace / "app", {"@playwright/test": "^1.40.0"})

    advice = _timeout_advice(str(workspace), "app")

    assert "--project=" in advice and "webServer" in advice
    assert "global.document" in advice and "refused elsewhere" in advice
    assert "read the file and assert on its contents" not in advice


@pytest.fixture(autouse=True)
def _the_host_s_free_memory_is_not_this_test_s(monkeypatch):
    """The sandbox refuses to start a command when the host is short of memory (`resources.enough_headroom`); measured
    on a host whose model servers held most of its memory, that refusal came before the timeout these tests pin."""
    from app.tools import resources

    monkeypatch.setattr(resources, "enough_headroom", lambda *args, **kwargs: (True, ""))


def _timed_out_in_its_own_container(monkeypatch) -> None:
    import subprocess

    from app.tools import sandbox

    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "container")
    monkeypatch.setattr(sandbox, "_docker_binary", lambda: "/usr/bin/docker")

    def docker(argv, *args, **kwargs):
        if argv[1] == "run":
            raise subprocess.TimeoutExpired(argv, kwargs.get("timeout") or 1)
        return subprocess.CompletedProcess(argv, 0, "", "")

    monkeypatch.setattr(sandbox.subprocess, "run", docker)


def _timed_out_in_this_container(monkeypatch) -> None:
    import subprocess

    from app.tools import sandbox

    monkeypatch.setenv("SANDBOX_EXECUTION_MODE", "in-container")
    monkeypatch.setattr(sandbox.SandboxExecutor, "_resolve_executable",
                        staticmethod(lambda name, *args, **kwargs: "/usr/bin/" + name))

    def runs_out(argv, **kwargs):
        raise subprocess.TimeoutExpired(argv, kwargs.get("timeout") or 1, output="", stderr="")

    monkeypatch.setattr(sandbox, "_run_and_watch_the_tree", runs_out)


@pytest.mark.parametrize("where", [_timed_out_in_its_own_container, _timed_out_in_this_container])
def test_a_timeout_and_the_refusal_to_repeat_it_both_say_browsers_work_here(workspace: Path, monkeypatch, where) -> None:
    """The timeout itself and the refusal to repeat it say the same thing, wherever the command ran."""
    from app.tools.sandbox import SandboxExecutor

    _manifest(workspace / "app", {"@playwright/test": "^1.40.0"})
    monkeypatch.setenv("ALLOW_COMMAND_EXECUTION", "true")
    where(monkeypatch)
    suite = ["npx", "playwright", "test"]

    timed_out = SandboxExecutor.execute(suite, str(workspace), "testing_specialist", working_directory="app")
    refused = SandboxExecutor.execute(suite, str(workspace), "testing_specialist", working_directory="app")

    assert "timed out" in timed_out["error"] and "--project=" in timed_out["error"]
    assert "Not running this again" in refused["error"] and "--project=" in refused["error"]


def test_the_plain_advice_claims_nothing_false_and_names_a_runner_left_watching(workspace: Path) -> None:
    """A browser runner can be installed here at any time; a workspace without one yet is not a machine without
    browsers. And one run's `npm test` was `vitest` - watch mode - and ran the full 300 seconds: the cause is named
    without naming a runner."""
    advice = _timeout_advice(str(workspace), "app")

    assert "no browser" not in advice
    assert "read the file and assert on its contents" not in advice
    assert "watches for changes by default" in advice and "run-once mode" in advice
    assert "vitest" not in advice.lower()


def test_a_command_that_is_not_a_test_run_gets_the_general_advice(workspace: Path) -> None:
    """One run's testing specialist started `node server.js`, which never exits,
    and was told "the likely causes are different" from the server it was."""
    general = _timeout_advice(str(workspace), "app")
    _manifest(workspace / "app", {"@playwright/test": "^1"})

    assert _timeout_advice(str(workspace), "app", ["node", "server.js"]) == general
    assert "--project=" in _timeout_advice(str(workspace), "app", ["npx", "playwright", "test"])
