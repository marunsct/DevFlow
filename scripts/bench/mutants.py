"""Build a benchmark's wrong references: its `reference/` with the bugs `mutants.json` names put in.

A reference that scores full marks proves the tests pass a right product; it does not prove they fail a wrong one.
Each entry of `<bench>/mutants.json` is one plausible bug (a refusal that saves all the same, totals that keep a
deleted record, a missing file that is no error) as exact text edits to the reference, with the tests that must
catch it (`caught_by`). Build them and score each like any product:

    python scripts/bench/mutants.py <benchmark dir> <out dir>          # one folder per mutant
    python scripts/bench/score.py <out dir>/<mutant> <benchmark dir> /tmp/out.json
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path


def mutants_of(bench: Path) -> list[dict]:
    path = bench / "mutants.json"
    return json.loads(path.read_text()) if path.is_file() else []


def build(bench: Path, mutant: dict, dest: Path) -> Path:
    """The reference copied to `dest` with the mutant's edits made; each edit's text must be there exactly once."""
    shutil.copytree(bench / "reference", dest)
    for edit in mutant["edits"]:
        target = dest / edit["file"]
        text = target.read_text(encoding="utf-8")
        found = text.count(edit["old"])
        if found != 1:
            raise ValueError(f"{mutant['name']}: the text to change is in {edit['file']} {found} times, not once")
        target.write_text(text.replace(edit["old"], edit["new"]), encoding="utf-8")
    return dest


if __name__ == "__main__":
    bench, out = Path(sys.argv[1]), Path(sys.argv[2])
    for mutant in mutants_of(bench):
        print(build(bench, mutant, out / mutant["name"]))
