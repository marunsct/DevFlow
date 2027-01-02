"""A stranger replay that fails at release is first given to one fixer, limited to the files it names (switch).

A hold for the README's start line or the CI file's test command sends the whole last sprint round again: a plan, work
orders, builders, a test round and a review. Measured on one delivered product that passed every locked test: two such
holds took 2 of its 3.7 active hours, and one pass broke the suite and was rolled back. With
`RELEASE_HOLD_ONE_FIXER` on, each file the failure names is rewritten once, with the failure as the defect; the change
is measured by the harness's own fix guard, which puts it back if it broke a test that passed; and the replay runs
again. What it still finds holds the release as before.

Findings of a review are not fixed this way: nothing measures whether one is closed.

A switch, off until measured: a wrong README line may need a change the named files do not hold, and the one fixer then
costs its calls and a replay before the same hold.
"""
from __future__ import annotations

import logging
import re
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Iterable

from app.observability.degraded import degraded
from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

ON_BY_DEFAULT = False
#: The fix's stage name, for its measurement and its commit.
FIX_STAGE = "defect_fix_at_release"
#: What the run's log and transcript say when it ran; the audit's switch-firing check reads it.
SAID = "The release hold's one fixer changed"
RECORD_KIND = "release_hold_one_fixer"
#: Files one hold rewrites, at most.
MOST_FILES = 3
_A_NAMED_FILE = re.compile(r"(?<![\w./-])(?:[\w@.-]+/)*[\w@-][\w@.-]*\.[A-Za-z]\w{0,9}(?![\w/-])")
WHAT_IS_WANTED = ("The README's lines, the project's own start and test configuration and the product agree, so the "
                  "command runs as written from a fresh copy and does what the README says.")


def enabled() -> bool:
    from app.graph import one_pass_when_green

    # A green product in one pass has no new plan for this either while one fixer can answer it.
    return is_on("RELEASE_HOLD_ONE_FIXER", ON_BY_DEFAULT) or one_pass_when_green.enabled()


def files_to_rewrite(gaps: Iterable[str], root: str | Path, project: str, locked: Iterable[str] = ()) -> list[str]:
    """The product's own files the failures name, the README first where one names a start line; at most `MOST_FILES`.

    A test report names a file by its path or its name alone; a name two files have names neither. The locked suite,
    the harness's own files and what git ignores are never among them."""
    from app.stacks.release_docs import README_NAMES
    from app.tools.version_control import shipped_files

    root = Path(root)
    ours = [str(path) for path in shipped_files(root, project) or []]
    kept = set(locked)
    ours = [path for path in ours if path not in kept and not PurePosixPath(path).parts[0].startswith(".")]
    found: list[str] = []
    for gap in gaps:
        if "README" in gap:
            found += [path for path in ours if path in {(PurePosixPath(project) / name).as_posix() for name in README_NAMES}]
        for named in _A_NAMED_FILE.findall(gap):
            same = [path for path in ours if path == named or path.endswith("/" + named.removeprefix("./"))]
            found += same if len(same) == 1 else []
    return list(dict.fromkeys(found))[:MOST_FILES]


def the_defect(gaps: list[str], path: str, owner: str) -> Any:
    from app.agents.specialists import ReportedDefect

    said = "\n".join(gaps)
    return ReportedDefect(
        description=f"Following only the README and the CI file, the product could not be used as written: {said}"[:3_000],
        severity="major",
        reproduction_steps="Run the command named, as written, from a fresh copy of the product.",
        expected_behavior=WHAT_IS_WANTED,
        actual_behavior=said[:3_000],
        affected_files=[path],
        owner=owner,
    )


def tried(gaps: list[str], files: list[str], rewrite: Callable[[str], list[str]], replay: Callable[[], list[str]],
          guard: tuple[Callable[[], str], Callable[[str], list[str]]]) -> list[str] | None:
    """What the replay finds once each of `files` was rewritten once; None when nothing was changed and kept.

    `guard` is (before, after) of the harness's fix guard: after a change that broke a passing test, it has put the
    change back and says what broke."""
    if not gaps or not files:
        return None
    base = guard[0]()
    changed = [name for path in files for name in rewrite(path)]
    if not changed:
        return None
    broken = guard[1](base)
    if broken:
        logger.warning("The one fixer of the release hold broke %d test(s); put back", len(broken))
        return None
    left = replay()
    message = f"{SAID} {', '.join(changed)}; the replay finds {len(left)} gap(s)"
    logger.info(message)
    from app.observability.transcript import _run_id_from_config, record

    record(_run_id_from_config(), "release", RECORD_KIND, message=message)
    return left


def after_one_fixer(state: Any, ctx: Any, root: str, gaps: list[str]) -> list[str] | None:
    """`tried` with the run's own fixer, guard and stranger replay; None when off or it could not. Never raises."""
    if not enabled() or not gaps:
        return None
    try:
        from app.acceptance import stranger_replay, suite
        from app.graph import engineering
        from app.graph.escalation import _the_fixer_s_model
        from app.graph.rewritten_fixes import fix_by_rewriting

        model = _the_fixer_s_model(state, ctx)
        if model is None:
            return None
        project = (suite.location(root) or ("", ""))[0]
        locked = [path.relative_to(Path(root)).as_posix() for path in suite.suite_files(root)
                  if path.is_relative_to(Path(root))]
        owner = engineering._owner_of(state, "")  # noqa: SLF001 - as the fix after an escalation asks it

        def rewrite(path: str) -> list[str]:
            output = fix_by_rewriting(
                the_defect(gaps, path, owner), root, model, specification=state.get("technical_specification"),
                stack=getattr(state.get("stack_selection"), "technology_stack", None), files=[path],
                may_name_another=False)
            return list(getattr(output, "changed_files", None) or [])

        return tried(
            gaps, files_to_rewrite(gaps, root, project, locked), rewrite,
            lambda: stranger_replay.what_a_stranger_finds(root),
            (lambda: engineering.before_a_fix(root, FIX_STAGE),
             lambda base: engineering.after_a_fix(root, base, FIX_STAGE, "the release's stranger replay")))
    except Exception as error:  # noqa: BLE001 - the release is held as before
        from app.models.call_gate import raise_if_the_run_stopped

        raise_if_the_run_stopped(error)
        degraded("release.one_fixer", error)
        return None


__all__ = ["FIX_STAGE", "MOST_FILES", "WHAT_IS_WANTED", "after_one_fixer", "enabled", "files_to_rewrite", "RECORD_KIND", "SAID", "the_defect",
           "tried"]


declare_switch("RELEASE_HOLD_ONE_FIXER", "Efficiency", signal=SAID, record=RECORD_KIND, review_by="2027-01-31")
