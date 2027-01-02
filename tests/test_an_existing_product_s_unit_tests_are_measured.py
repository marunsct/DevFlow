"""A run that builds on existing code measures the product's own unit tests, as a run that set its project up does.

Measured on a frozen week: every later part of a brief built in parts and every change to a delivered product had no
project record, so the harness ran its unit tests at no round and said nothing (M2.37).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from app import ci
from app.acceptance import suite
from app.acceptance.regression_contract import mark_seeded
from app.graph import acceptance_nodes, delivery
from app.graph.workflow import _run_unit_tests_procedurally
from app.server.models import WorkspaceSource
from app.server.seeding import seed_workspace
from app.stacks import contract, pack_named
from app.stacks import scaffold as scaffolding
from workflow_nodes import a_test_round

PROJECT = "price-list"
CODE = {
    "prices.py": "def total(prices):\n    return sum(prices)\n",
    "tests/test_prices.py": "from prices import total\n\n\ndef test_adds_the_prices():\n    assert total([1, 2]) == 3\n",
}
SERVER = '''import os
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.path == "/prices" else 404)
        self.end_headers()
        self.wfile.write(os.environ["DATA_DIR"].encode())


if __name__ == "__main__":
    HTTPServer(("127.0.0.1", int(os.environ["PORT"])), Handler).serve_forever()
'''


def _commands_run_here(root):
    """The sandbox's edge: installs succeed without a network, tests run for real on this interpreter."""
    def run(argv, category, project):
        if category != "test":
            return {"returncode": "0", "stdout": "", "stderr": ""}
        argv = [sys.executable, *(part for part in argv[1:] if not str(part).startswith("--timeout="))]
        done = subprocess.run(argv, cwd=Path(root) / project, capture_output=True, text=True,
                              env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        return {"returncode": str(done.returncode), "stdout": done.stdout, "stderr": done.stderr}

    return run


@pytest.fixture(autouse=True)
def _the_sandbox(monkeypatch):
    monkeypatch.setattr(scaffolding, "sandbox_runner", _commands_run_here)


def _project(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        (root / PROJECT / name).parent.mkdir(parents=True, exist_ok=True)
        (root / PROJECT / name).write_text(text)
    (root / ".project-directory").write_text(PROJECT + "\n")
    return root


def _existing(tmp_path: Path, files: dict[str, str] = CODE) -> Path:
    root = tmp_path / "workspace"
    root.mkdir()
    _project(root, files)
    mark_seeded(root, {"type": "archive"})
    return root


def _set_up(root: Path, *, language: str = "Python", kind: str = "library") -> dict:
    stack = SimpleNamespace(language=language, product_kind=kind, framework="", testing_framework="")
    return acceptance_nodes.scaffold(
        {"repository": SimpleNamespace(root_path=str(root)), "stack_pack": None, "stack_selection":
         SimpleNamespace(technology_stack=stack), "product_intake": SimpleNamespace(product_name="Price list")},
        {"configurable": {}}, SimpleNamespace(model=None, checkpointer=None, repo_root=str(root), allow_subdirectories=True))


def _a_fast_round(root: Path, monkeypatch) -> list[str]:
    """What the defects of a harness-run test round say, beside a locked suite that passes."""
    monkeypatch.setenv("DELIVERY_MODE", "fast")
    update, _ = a_test_round(root, patches={
        "app.graph.workflow._run_unit_tests_procedurally": _run_unit_tests_procedurally,
        "app.graph.acceptance_nodes.suite.is_locked": lambda root: True,
        "app.graph.acceptance_nodes.suite.last_result": lambda root: {"ran": True, "failed": 1},
        "app.graph.acceptance_nodes._failing_due": lambda state: (["AC-1"], ""),
    })
    return [f"{d.description}\n{d.actual_behavior}" for d in update["remediation"].defects]


def test_a_continued_product_s_failing_unit_test_is_named_by_the_test_round(tmp_path, monkeypatch):
    root = _existing(tmp_path)
    _set_up(root)
    assert _run_unit_tests_procedurally(str(root))[0] is True
    (root / PROJECT / "prices.py").write_text("def total(prices):\n    return 0\n")

    said = "\n".join(_a_fast_round(root, monkeypatch))

    assert "The unit tests fail" in said and "test_adds_the_prices" in said


def test_the_baseline_taken_when_the_suite_is_locked_holds_the_product_s_unit_tests(tmp_path):
    root = _existing(tmp_path)
    _set_up(root)

    snapshot = ci.take(root, "accepted", runner=_commands_run_here(root))

    assert snapshot.unit_ran and [o for name, o in snapshot.unit.items() if "test_adds_the_prices" in name] == ["passed"]


def test_a_finished_run_s_project_record_goes_with_its_product(tmp_path, monkeypatch):
    monkeypatch.setenv("CHANGE_REQUEST_RUNS", "on")
    finished, new = tmp_path / "finished", tmp_path / "new"
    finished.mkdir(), new.mkdir()
    _project(finished, CODE)
    pack = pack_named("python-http-api")
    contract.write(finished, pack, PROJECT, "Price list")
    (finished / contract.INSTALLED_FILE).write_text(json.dumps({"manifests": "x"}))

    seed_workspace(new, WorkspaceSource(type="run", run_id="r"), resolve_upload=lambda _: None,
                   resolve_run=lambda _: finished)
    update = _set_up(new, kind="http_api")

    assert update["stack_pack"] == pack.name and contract.kept_paths(new) == contract.kept_paths(finished)
    assert (new / PROJECT / "acceptance" / "conftest.py").is_file(), "its kept test setup is put in place"
    assert _run_unit_tests_procedurally(str(new))[0] is True


def test_a_product_with_no_unit_test_yet_does_not_fail_them(tmp_path):
    root = _existing(tmp_path, {"prices.py": CODE["prices.py"]})
    _set_up(root)

    assert _run_unit_tests_procedurally(str(root))[0] is True


def test_a_served_product_s_suite_starts_it_itself_on_an_empty_data_folder(tmp_path):
    root = _existing(tmp_path, {"server.py": SERVER, "start.sh": f"exec {sys.executable} server.py\n"})
    _set_up(root, kind="http_api")
    (root / PROJECT / "acceptance" / "test_prices.py").write_text(
        "import os\nimport httpx\n\n\ndef test_ac1_answers(base_url):\n"
        "    answered = httpx.get(f'{base_url}/prices')\n    assert answered.status_code == 200\n"
        "    assert os.listdir(answered.text) == []\n")

    result = suite.run(root, runner=_commands_run_here(root))

    assert result.ran and result.report.passed == 1 and not result.report.failed


def test_what_could_not_be_measured_is_a_gap_at_release(tmp_path, monkeypatch):
    root = _existing(tmp_path, {"main.zig": "pub fn main() void {}\n", "build.sh": "true\n"})

    update = _set_up(root, language="Zig")

    assert contract.read(root) is None and update["scaffold_result"]["ok"]
    monkeypatch.setattr("app.graph.workflow._stop_if_cancelled", lambda run_id: None)
    released = delivery.release({"repository": SimpleNamespace(root_path=str(root)), "stranger_replay_held_the_release":
                                 True, "scaffold_result": update["scaffold_result"]}, {"configurable": {}}, None)
    assert any("did not run the product's unit tests" in gap for gap in released["completion_gaps"])


def test_a_product_whose_suite_declares_its_command_is_run_by_it_and_recorded_with_it(tmp_path):
    root = _existing(tmp_path, {**CODE, "acceptance/run.json": json.dumps(
        {"command": ["python", "-m", "pytest", "acceptance", "--junitxml=out/a.xml"], "report": "out/a.xml"}),
        "acceptance/test_prices.py": "def test_ac1_total():\n    pass\n"})
    _set_up(root, kind="browser_app")

    suite.lock(root)
    result = suite.run(root, runner=_commands_run_here(root))

    assert result.ran and result.report.passed == 1
    assert contract.read(root)["acceptance_test"][1:] == ["-m", "pytest", "acceptance", "--junitxml=out/a.xml"]
