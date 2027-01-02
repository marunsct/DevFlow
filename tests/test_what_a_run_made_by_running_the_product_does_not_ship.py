"""The data a run's tests wrote, its logs, reports, temporary homes and compiled programs are kept out of a product's
history and out of its release; what the product held before, or a stage wrote, stays (M2.22)."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.acceptance.regression_contract import mark_seeded
from app.graph import delivery
from app.tools.version_control import commit_all, commit_milestone, initialise_repository

PROJECT = "price-list"
REPORT = '<?xml version="1.0"?>\n<testsuites><testsuite name="s"><testcase name="t"/></testsuite></testsuites>'


def _write(root: Path, files: dict[str, str | bytes]) -> None:
    for name, content in files.items():
        path = root / PROJECT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode())


def _a_product(tmp_path: Path, *, seeded: bool = True, files: dict[str, str | bytes] | None = None) -> Path:
    root = tmp_path / "workspace"
    root.mkdir()
    (root / ".project-directory").write_text(PROJECT + "\n")
    _write(root, files or {"server.py": "import os\nDATA_DIR = os.environ.get('DATA_DIR', 'data')\n",
                           "data/seed.json": "[]"})
    initialise_repository(root)
    commit_all(root, "As it was delivered")
    if seeded:
        mark_seeded(root, {"type": "archive"})
    return root


LEFT = {"data/prices.json": '[{"name": "left by a test"}]', "debug.log": "x", "first-run.xml": REPORT,
        "-workspace-.agent-home-tmp-a1/secret.bin": "k", "~/.cache/x": "x", "service": b"\x7fELF" + b"\0" * 40}


def _tracked(root: Path) -> set[str]:
    listed = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True, text=True).stdout
    return {name.removeprefix(PROJECT + "/") for name in listed.split("\0") if name.startswith(PROJECT)}


def _released(root: Path, monkeypatch) -> dict:
    monkeypatch.setattr("app.graph.workflow._stop_if_cancelled", lambda run_id: None)
    monkeypatch.setattr(delivery, "_unit_tests_failing", lambda root: [])
    return delivery.release({"repository": SimpleNamespace(root_path=str(root)),
                             "stranger_replay_held_the_release": True}, {"configurable": {}}, None)


@pytest.mark.parametrize("commit", [lambda root: commit_all(root, "A fix"),
                                    lambda root: commit_milestone(root, sprint=1, goal="Prices")], ids=["fix", "sprint"])
def test_no_commit_of_a_change_holds_what_the_run_left(tmp_path, commit):
    root = _a_product(tmp_path)
    _write(root, {**LEFT, "prices.py": "PRICES = []\n"})

    commit(root)

    assert _tracked(root) == {"server.py", "data/seed.json", "prices.py"}


def test_the_release_of_a_change_removes_it_and_keeps_what_was_there(tmp_path, monkeypatch):
    root = _a_product(tmp_path)
    _write(root, LEFT)

    _released(root, monkeypatch)

    assert not [name for name in LEFT if (root / PROJECT / name).exists()]
    assert (root / PROJECT / "data" / "seed.json").is_file()


def test_one_that_cannot_be_removed_is_a_gap(tmp_path, monkeypatch):
    root = _a_product(tmp_path)
    _write(root, {"data/prices.json": "[]"})
    (root / PROJECT / "data").chmod(0o555)
    try:
        released = _released(root, monkeypatch)
    finally:
        (root / PROJECT / "data").chmod(0o755)

    assert any("data/prices.json" in gap for gap in released["completion_gaps"])


def test_a_data_file_a_stage_wrote_ships(tmp_path, monkeypatch):
    root = _a_product(tmp_path)
    _write(root, {"data/currencies.json": '["JPY"]'})
    from app.analysis import project_memory

    monkeypatch.setattr(project_memory, "creators", lambda root: {f"{PROJECT}/data/currencies.json": "specialist"})
    commit_all(root, "Currencies")
    _released(root, monkeypatch)

    assert "data/currencies.json" in _tracked(root) and (root / PROJECT / "data" / "currencies.json").is_file()


def test_a_data_folder_no_setting_names_is_left_alone(tmp_path):
    root = _a_product(tmp_path, files={"lib.py": "TABLE = open('data/table.csv').read()\n"})
    _write(root, {"data/table.csv": "a,b\n"})
    commit_all(root, "The table")

    assert "data/table.csv" in _tracked(root)


def test_a_compiled_program_the_start_file_runs_without_building_it_ships(tmp_path):
    root = _a_product(tmp_path, seeded=False, files={"start.sh": "exec ./service\n", "b/start.sh": "x\n"})
    _write(root, {"service": LEFT["service"], "other": LEFT["service"]})
    commit_all(root, "Built")

    assert "service" in _tracked(root) and "other" not in _tracked(root)
