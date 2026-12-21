"""The benchmark's mutation probe puts a changed file back so that no cache takes it for the one it just ran.

Measured on a run whose entry module held `==`: the first change (`==` made `!=`, same size) was undone within the same
second the interpreter had stamped its compiled copy with, so the next 36 changes all ran the broken copy - every one
turned all 19 acceptance tests red and the run read "0 conclusive changes of 37". The probe inside a release already
moved the time past both the change and now; the benchmark's own copy of the probe restored the bytes and nothing else.
"""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]


def _mutate_module():
    spec = importlib.util.spec_from_file_location("bench_mutate", ROOT / "scripts" / "bench" / "mutate.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_a_file_put_back_after_a_change_is_newer_than_the_change(tmp_path, monkeypatch):
    mutate = _mutate_module()
    project = tmp_path / "ws"
    project.mkdir()
    (project / "mod.py").write_text("OK = 1 == 1\n")
    monkeypatch.setattr("app.stacks.contract.the_pack", lambda root: None)
    monkeypatch.setattr("app.acceptance.suite.location", lambda root: ("",))
    monkeypatch.setattr(mutate, "spread", lambda found, count: found)
    monkeypatch.setattr(mutate, "source_files", lambda project, kept: [])
    monkeypatch.setattr(mutate, "sites", lambda files, project: [
        {"file": "mod.py", "line": 1, "column": 8, "original": "==", "replacement": "!="}])
    monkeypatch.setattr("app.acceptance.mutation_guided._run_the_unit_tests", lambda root: set())
    seen = []

    def suite_run(root, save=False):
        modules = list(root.glob("mod.py"))
        seen.append(modules[0].stat().st_mtime)
        return SimpleNamespace(report=SimpleNamespace(tests=[SimpleNamespace(name="t", outcome="passed")]))

    monkeypatch.setattr("app.acceptance.suite.run", suite_run)
    kept = {}
    real_rmtree = mutate.shutil.rmtree

    def keep_the_copy(path, **kwargs):
        kept["mtime"] = next(Path(path).glob("mod.py")).stat().st_mtime

    monkeypatch.setattr(mutate.shutil, "rmtree", keep_the_copy)
    mutate.mutate(project, tmp_path / "out.json", 1, redraws=0)
    monkeypatch.setattr(mutate.shutil, "rmtree", real_rmtree)

    changed_at = seen[-1]
    assert kept["mtime"] > changed_at
    assert (project / "mod.py").read_text() == "OK = 1 == 1\n"
