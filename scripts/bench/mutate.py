"""How strong is a run's own locked acceptance suite? Break the product and see.

Runs inside the worker (it has the toolchains and the harness importable):

    python mutate.py <workspace> <result.json> [mutants]

A locked suite that passes says the product does what the tests check; it does
not say the tests check much. One run's suite passed 8 of 9 while the product
scored 2 of 10 on the hidden tests. This copies the workspace, makes one small
change to the product's source at a time - a comparison turned round, a
condition flipped, a constant changed - and runs the suite exactly the way the
harness does (`app.acceptance.suite.run`). A change the suite does not notice
is a behaviour no test holds the product to.

Every change is textual and works on any language whose source uses these
operators; a site inside a comment or a string literal is left alone. A change
can also be equivalent (behaves the same) - those survive by right, so the
score is a floor on suite strength, never a ceiling. A change that makes every
test fail usually broke the program outright; it counts as caught, is
marked, and is left out of the score.

A change that turns every test red is replaced by another draw, at most three times `mutants` more (enough when 3 of
4 break everything), until `mutants` changes are conclusive (review item 5).

The result: the baseline (tests that pass unmutated), each change with the
tests it turned red, the score (changes caught by a specific test / conclusive changes) and `base`, what the score
rests on (`0.62 over 8 conclusive change(s) of 13 tried`), to be quoted with it wherever the score is.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

# The changes and where they apply are the harness's own: `app.acceptance.mutation`
# runs the same probe at release, over fewer changes.
from app.acceptance.mutation import (  # noqa: E402 - run inside the worker, where `app` imports
    _seen_as_new,
    OPERATORS,
    apply,
    passing as _passing,
    source_files,
    sites,
    spread,
    the_base,
    until_conclusive,
)

#: Changes drawn at most past the wanted number, per change wanted: enough when 3 of 4 break everything.
REDRAWS_PER_WANTED = 3


def _left_out(directory: str, names: list[str]) -> set[str]:
    """What `copytree` leaves out: what cannot be copied - sockets and pipes a toolchain left behind, and files or
    folders the product's own tests made unreadable.

    Measured on a C# run: .NET's diagnostic sockets under `.agent-home/tmp` failed the copy, and the run had no
    mutation score. Measured on a CLI run: a test's file made unreadable (to check the product's error for it), left
    under `.agent-home/tmp`, failed the copy the same way.
    """
    import stat

    left = set()
    for name in names:
        path = os.path.join(directory, name)
        try:
            mode = os.lstat(path).st_mode
        except OSError:
            left.add(name)
            continue
        if stat.S_ISLNK(mode):
            continue
        if stat.S_ISREG(mode):
            readable = os.access(path, os.R_OK)
        elif stat.S_ISDIR(mode):
            readable = os.access(path, os.R_OK | os.X_OK)
        else:
            readable = False
        if not readable:
            left.add(name)
    return left


def copy_of(workspace: Path, copy: Path) -> None:
    """`workspace` copied to `copy`, links kept as links, and what cannot be copied left out (`_left_out`)."""
    shutil.copytree(workspace, copy, symlinks=True, ignore=_left_out)


def mutate(workspace: Path, out: Path, count: int = 12, redraws: int | None = None) -> dict:
    """The run's mutation result, written to `out`: `count` conclusive changes wanted, at most `redraws` (default three
    `count`) drawn past them in place of changes that broke everything."""
    # Beside the workspace, on the data volume: in container mode the suite runs in a sibling container that can mount
    # only that volume. Measured: a copy under the worker's /tmp could not be mounted, every container-mode run read
    # "no test passes on the unchanged product", and its mutation score went unrecorded.
    copy = workspace.parent / f".mutate-{workspace.name}-{int(time.time())}"
    copy_of(workspace, copy)
    try:
        return _mutate_the_copy(workspace, copy, out, count, redraws)
    finally:
        shutil.rmtree(copy, ignore_errors=True)


def _mutate_the_copy(workspace: Path, copy: Path, out: Path, count: int, redraws: int | None) -> dict:
    from app.acceptance import suite
    from app.stacks import contract

    found = contract.the_pack(copy)
    project_name = str(found[1].get("project")) if found else (suite.location(copy) or ("",))[0]
    project = copy / project_name if project_name else copy

    baseline = suite.run(copy, save=False)
    held = _passing(baseline)
    result: dict = {"workspace": str(workspace), "baseline_passing": sorted(held), "mutants": []}
    if not held:
        result["problem"] = "no test passes on the unchanged product, so no change can be caught"
        out.write_text(json.dumps(result, indent=2))
        return result

    # The product's unit tests too: mutation-guided tests (QM.2) write unit tests proven to catch a change, and a
    # score of the suite alone never showed them. `score` stays the suite's, for comparison across runs.
    from app.acceptance import mutation_guided

    unit_held = mutation_guided._passing(mutation_guided._run_the_unit_tests(copy)) or set()
    kept = set(found[0].kept_files) if found else set()

    def measure(site: dict) -> dict:
        original = apply(project, site)
        try:
            after = suite.run(copy, save=False)
            unit_after = mutation_guided._passing(mutation_guided._run_the_unit_tests(copy)) if unit_held else None
        finally:
            path = project / site["file"]
            changed_at = path.stat().st_mtime
            path.write_bytes(original)
            # Past both the change and now: a runtime that trusts a file's size and time to the second (Python's
            # bytecode) would otherwise run the change just undone for every change after it.
            _seen_as_new(path, changed_at)
        turned_red = sorted(held - _passing(after))
        unit_red = sorted(unit_held - unit_after) if unit_after is not None else []
        return {
            **site,
            "caught": bool(turned_red),
            "everything_failed": bool(turned_red) and len(turned_red) == len(held),
            "turned_red": turned_red,
            "unit_tests_turned_red": unit_red,
        }

    # A change that turns every test red measured nothing: another is drawn in its place, at most `redraws` more,
    # until `count` are conclusive (review item 5: Rust's scores rested on 13 conclusive changes of 59 tried).
    redraws = REDRAWS_PER_WANTED * count if redraws is None else redraws
    result["mutants"] = until_conclusive(sites(source_files(project, kept), project), count, redraws, measure)
    result["wanted"], result["redraw_bound"] = count, redraws
    result.update(scored(result["mutants"]))
    out.write_text(json.dumps(result, indent=2))
    return result


def scored(mutants: list) -> dict:
    """The mutation score with a change that broke the product outright left out as inconclusive (HR2.Q.6a).

    Measured over 2,247 stored mutants: 334 (15%) turned every test red - the product no longer worked at all - and
    counted as caught, which says nothing about whether any test holds the behaviour. `score_with_breaks` keeps the
    old figure.
    """
    tried = len(mutants)
    caught = sum(m["caught"] for m in mutants)
    broke = sum(bool(m.get("everything_failed")) for m in mutants)
    specific = sum(m["caught"] and not m.get("everything_failed") for m in mutants)
    # On the score's own base (LF.1723): a conclusive change a specific suite test or a unit test noticed, over the
    # conclusive changes. It counted a change that broke everything as caught and divided by all tried, so one Rust
    # run read 0.917 with the unit tests beside a suite score of 0.5 over its 2 conclusive changes of 12.
    with_unit = sum(not m.get("everything_failed") and (m["caught"] or bool(m.get("unit_tests_turned_red")))
                    for m in mutants)
    conclusive = tried - broke
    score = round(specific / conclusive, 3) if conclusive else None
    score_with_unit = round(with_unit / conclusive, 3) if conclusive else None
    return {
        "tried": tried,
        "caught": caught,
        "inconclusive": broke,
        # What the score rests on, always said beside it (review item 5): a 1.0 from 2 conclusive changes of 11 read
        # the same as one from 12 of 12.
        "conclusive": conclusive,
        "base": the_base(conclusive, tried, score),
        "score": score,
        "score_with_breaks": round(caught / tried, 3) if tried else None,
        "caught_by_a_specific_test": specific,
        "caught_with_unit_tests": with_unit,
        # What the in-run mutation-guided tests can move: the locked suite never changes after it is locked.
        "score_with_unit_tests": score_with_unit,
        "base_with_unit_tests": the_base(conclusive, tried, score_with_unit),
    }


if __name__ == "__main__":
    workspace, out = Path(sys.argv[1]), Path(sys.argv[2])
    count = int(sys.argv[3]) if len(sys.argv) > 3 else 12
    result = mutate(workspace, out, count)
    if "problem" in result:
        print(result["problem"])
        raise SystemExit(1)
    print(
        f"mutation score {result['base']} ({result['inconclusive']} broke everything; {result['wanted']} conclusive "
        f"wanted, at most {result['redraw_bound']} redrawn)"
    )
    print(
        f"locked suite caught {result['caught']} of {result['tried']} changes "
        f"(score {result['score']}); {result['caught_by_a_specific_test']} by a specific test "
        "rather than by everything failing; with the unit tests too "
        f"{result.get('caught_with_unit_tests')} (score {result.get('base_with_unit_tests')})"
    )
    for m in result["mutants"]:
        if not m["caught"]:
            print(f"  SURVIVED {m['file']}:{m['line']}  {m['original']} -> {m['replacement']}")
