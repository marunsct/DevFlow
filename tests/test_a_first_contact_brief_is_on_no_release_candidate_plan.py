"""A first-contact brief is run once, in a qualification batch, and on no release-candidate plan (review C5).

The first-contact pool's briefs are what the launch criterion Q6 is read on: briefs no harness version has run. The RC
plan takes every family in `benchmarks/` the fit check calls green or amber, so a new pool brief would be planned three
times a family the moment it was committed, and its first contact spent on a sweep.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _rc():
    spec = importlib.util.spec_from_file_location("loop_rc_first_contact", ROOT / "scripts" / "loop" / "rc.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _a_bench(root: Path, name: str, **spec) -> None:
    folder = root / name
    folder.mkdir(parents=True)
    (folder / "brief.md").write_text(f"# {name}\n\nA small brief.\n")
    (folder / "bench.json").write_text(json.dumps({"kind": "library", "runner": "pytest", **spec}))


def test_a_first_contact_family_is_left_out_of_the_plan_with_its_reason(tmp_path):
    _a_bench(tmp_path, "ordinary-lib")
    _a_bench(tmp_path, "held-lib", held_out_since="2026-01-01")
    _a_bench(tmp_path, "pool-lib", held_out_since="2026-01-02", first_contact=True)

    chosen, left = _rc().families(tmp_path, fit=lambda brief: {"verdict": "green"})

    assert [f["name"] for f in chosen] == ["held-lib", "ordinary-lib"]
    assert [name for name, _ in left] == ["pool-lib"] and "first-contact" in left[0][1]
