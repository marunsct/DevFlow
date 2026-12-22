"""Count, over stored workspaces, the unit test files the check at writing (LF.2349) would flag as not building or
loading, from what each workspace already holds - nothing is run and nothing is written.

    PYTHONPATH=src python scripts/bench/unit_tests_at_writing_offline.py <workspace dir> [<workspace dir> ...]
    PYTHONPATH=src python scripts/bench/unit_tests_at_writing_offline.py --transcripts <dir> <workspace dir> ...

Each argument is a run's workspace (the folder holding `.harness/` and the project). Use read-only copies: the script
only reads, but a workspace of a live run is the run's. For each it reads the pack's unit report on disk, else the
last unit run the harness kept (`.harness/unit-result.json`) and the compiler errors in its output, and sorts them with
`unit_tests_at_writing.read_the_report` / `read_the_compiler`, the readings the check itself uses. A stored workspace
is the state the run ended in, not the state at writing, so the count is of files that still did not build or load at
the end; one rewritten into shape before the end is not counted.

With `--transcripts <dir>` (each run's `<run>.jsonl` there, the workspace named `workspace-<run>`), it reads instead
what the run's first "The unit tests fail" defect said - the unit run after the build, before any fix - and counts the
runs whose first such defect says a unit test file of the workspace does not build or load (`does_not_load`): the
state the check at writing would have met.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))


def flagged(workspace: str | Path) -> dict:
    """What the check at writing reads in one stored workspace: the files that do not build or load, and those whose
    tests fail; `error` when it cannot read the workspace."""
    from app import ci
    from app.analysis.compiler_check import errors_in
    from app.graph import unit_tests_at_writing as at_writing
    from app.stacks import contract

    root = Path(workspace)
    record = contract.read(root)
    if record is None:
        return {"workspace": root.name, "error": "no pack contract"}
    project = str(record.get("project") or "")
    report = ci.unit_outcomes_in_the_pack_s_report(root)
    if report is not None and report[1]:
        reading = at_writing.read_the_report(root, project, report[0], ci.unit_failure_messages_in_the_pack_s_report(root))
        source = "the pack's unit report"
    else:
        try:
            kept = json.loads((root / ci.UNIT_RUN_FILE).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            kept = {}
        output = str((kept or {}).get("output") or "")
        reading = at_writing.read_the_compiler(root, errors_in(output, root / project, root))
        source = "the kept unit run's compiler lines"
        if not reading.did_not_load and at_writing.does_not_load(output):
            from app.stacks import unit_test_home

            prefix = project.strip("/") + "/" if project else ""
            named = [path for path in unit_test_home.unit_test_files(root)
                     if path in output or (prefix and path.startswith(prefix) and path[len(prefix):] in output)]
            if len(named) == 1:
                reading.did_not_load[named[0]] = output[-600:]
                source = "the kept unit run's output"
    return {"workspace": root.name, "source": source, "did_not_load": sorted(reading.did_not_load),
            "failing": sorted(reading.failing), "product_side": sorted(reading.product_side),
            "product_does_not_build": reading.product_does_not_build}


#: How the test round's unit-tests-fail defect begins (`workflow.UNIT_TESTS_FAIL`).
UNIT_TESTS_FAIL = "The unit tests fail."


def unit_defects(transcript: Path) -> list[dict]:
    """The run's raised defects that say the unit tests fail, in order."""
    try:
        lines = transcript.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    found = []
    for line in lines:
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if (record.get("kind") == "defect" and record.get("event") == "raised"
                and str(record.get("description") or "").startswith(UNIT_TESTS_FAIL)):
            found.append(record)
    return found


def says_a_test_file_does_not_build(said: str, root: Path, project: str) -> bool:
    """Whether a defect's words say a unit test file did not build or load: the runner's or the compiler's wording
    (`does_not_load`), or a compiler error the project's compiler reader places in a test file."""
    from app.analysis.compiler_check import errors_in
    from app.analysis.file_kinds import classify_file
    from app.graph import unit_tests_at_writing as at_writing

    if at_writing.does_not_load(said):
        return True
    try:
        errors = errors_in(said.replace(" [ERROR] ", "\n[ERROR] "), root / project, root)
    except Exception:  # noqa: BLE001 - read by its words alone
        return False
    return any(classify_file(str(error.get("file") or "")) == "test" for error in errors)


def flagged_at_the_first_round(workspace: str | Path, transcripts: Path) -> dict:
    """Whether the run's first unit-tests-fail defect (and any of them) says a unit test file does not build or load."""
    from app.stacks import contract, unit_test_home

    root = Path(workspace)
    run = root.name.removeprefix("workspace-")
    defects = unit_defects(transcripts / f"{run}.jsonl")
    if not defects:
        return {"workspace": root.name, "error": "no unit-tests-fail defect in its transcript"}
    project = str((contract.read(root) or {}).get("project") or "").strip("/")
    said = str(defects[0].get("description") or "")
    named = [path for path in unit_test_home.unit_test_files(root)
             if path in said or (project and path.startswith(project + "/") and path[len(project) + 1:] in said)]
    first = says_a_test_file_does_not_build(said, root, project)
    later = [str(d.get("stage")) for d in defects[1:]
             if says_a_test_file_does_not_build(str(d.get("description") or ""), root, project)]
    return {"workspace": root.name, "stage": defects[0].get("stage"), "first_does_not_build": first,
            "named_on_disk": named if first else [], "later_rounds_not_building": later, "said": said[:300]}


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    if argv[0] == "--transcripts":
        transcripts, workspaces = Path(argv[1]), argv[2:]
        rows = [flagged_at_the_first_round(path, transcripts) for path in workspaces]
        for row in rows:
            print(json.dumps(row))
        readable = [row for row in rows if "error" not in row]
        first = [row for row in readable if row["first_does_not_build"]]
        anywhere = [row for row in readable if row["first_does_not_build"] or row["later_rounds_not_building"]]
        print(f"{len(first)} of {len(readable)} runs' first unit-tests-fail defect says a unit test file does not "
              f"build or load; {len(anywhere)} of {len(readable)} say so in any round "
              f"({len(rows) - len(readable)} runs raised no such defect)")
        return 0
    rows = [flagged(path) for path in argv]
    for row in rows:
        print(json.dumps(row))
    readable = [row for row in rows if "error" not in row]
    hit = [row for row in readable if row["did_not_load"]]
    print(f"{len(hit)} of {len(readable)} workspaces hold a unit test file that does not build or load "
          f"({len(rows) - len(readable)} unreadable); {sum(len(r['did_not_load']) for r in hit)} file(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
