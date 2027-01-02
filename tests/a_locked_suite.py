"""A workspace with a locked acceptance suite, no product and no runner: what the tests of its repair stand on.

Not a test module. Files are given by name under the suite's folder; the last measurement as {test name: outcome}.
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from app.acceptance import junit, suite

PROJECT = "shop"


def criteria_of(outcomes: dict[str, str], messages: dict[str, str] | None = None) -> dict:
    """The saved measurement's criteria: each test under the criterion its tag names, AC-1 without one."""
    found: dict[str, dict] = {}
    for name, outcome in outcomes.items():
        cid = next((tag for tag in junit.tags_in(name) if tag.startswith("AC-")), "AC-1")
        entry = found.setdefault(cid, {"id": cid, "text": "It works", "status": "passing", "tests": []})
        entry["tests"].append({"name": name, "outcome": outcome, "message": (messages or {}).get(name, "")})
        entry["status"] = "failing" if "failed" in {t["outcome"] for t in entry["tests"]} else "passing"
    return found


def measured(root: Path, outcomes: dict[str, str], messages: dict[str, str] | None = None, **more) -> None:
    """Keep `outcomes` as the suite's last measurement."""
    values = list(outcomes.values())
    root = Path(root)
    (root / suite.RESULT_FILE).parent.mkdir(parents=True, exist_ok=True)
    (root / suite.RESULT_FILE).write_text(json.dumps({
        "ran": True, "passed": values.count("passed"), "failed": values.count("failed"),
        "criteria": criteria_of(outcomes, messages), **more}))


def locked(root: Path, files: dict[str, str], outcomes: dict[str, str] | None = None, *, pattern: str = "test_*.py",
           criteria: tuple[str, ...] = ("AC-1", "AC-2"), messages: dict[str, str] | None = None) -> Path:
    """The suite's folder, its `files` locked and last measured as `outcomes`."""
    (root / ".project-directory").write_text(f"{PROJECT}\n")
    (root / ".harness").mkdir(parents=True, exist_ok=True)
    (root / ".harness" / "stack-pack.json").write_text(json.dumps({
        "pack": "a-pack-this-host-does-not-have", "project": PROJECT, "acceptance_dir": "acceptance",
        "acceptance_pattern": pattern, "acceptance_report": "test-results/acceptance.xml"}))
    folder = root / PROJECT / "acceptance"
    folder.mkdir(parents=True)
    for name, text in files.items():
        (folder / name).write_text(text)
    suite.save_criteria(root, [SimpleNamespace(id=cid, text="It works", source="brief") for cid in criteria])
    suite.lock(root)
    if outcomes is not None:
        measured(root, outcomes, messages)
    return folder


def sent_for_repair(root: Path, names: list[str], **on) -> None:
    suite.unlock(root)
    suite.repairing(root, names, **on)


def ran(outcomes: dict[str, str]) -> suite.AcceptanceResult:
    """A run of the suite as its runner reports it."""
    return suite.AcceptanceResult(ran=True, report=junit.Report(found=True, tests=[
        junit.TestResult(name=name, outcome=outcome) for name, outcome in outcomes.items()]))
