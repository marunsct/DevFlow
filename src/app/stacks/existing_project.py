"""The project record of a product the run builds on as it is, so nothing that reads it is off (M2.37).

Every measurement the harness takes of a product - its unit run at each test round and at the suite's lock, the
compiler, the production build, the probes, the release replay, the sandbox's image and data folder - reads
`.harness/stack-pack.json`, which only a scaffold wrote. A run that starts from existing code had none: measured on a
frozen week, every later part of a brief built in parts and every change run had 0 unit tests measured by the harness,
and each of those checks answered "nothing recorded" without a word.

Two ways to have one:

- a run seeded from a finished run carries that run's record with the product it describes (`carry`): the same project
  on the same setup, whose kept files and commands hold as they did;
- any other existing project is tried against the commands that fit its language with nothing assumed about its layout
  (`app.stacks.packs._existing`), then against the chosen pack's own, and the first the project proves is recorded
  (`set_up`). Proven means what it means for a setup: a failing test written beside the product's own is reported as
  failed (`runner_check`). A served product's suite gets the service pack's fixtures, proven by one request that the
  product answers, so its tests start the product themselves, each file on an empty data folder (M2.22).

What cannot be proven is not recorded, and is said: in the decision, and as a gap at release (`gap`).
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Sequence

from app.acceptance import junit
from app.stacks import StackPack, contract, runner_check

logger = logging.getLogger(__name__)

#: In the project record: the project was there before the run, and is built on as it is.
EXISTING = "existing"
#: What was tried on an existing project and what came of it.
NOTE_FILE = ".harness/existing-project.json"
#: Characters of why a command was not proven, in the gap.
MOST_WHY = 400

Runner = Callable[[Sequence[str], str, str], dict[str, Any]]


@dataclass
class SetUp:
    """What the harness can measure on an existing project: the record's pack, or "" when none is recorded."""

    pack: str = ""
    unit: bool = False
    acceptance: bool = False
    said: str = ""
    tried: list[str] = field(default_factory=list)


def carry(finished: str | Path, workspace: str | Path) -> bool:
    """Write the finished run's project record into a workspace seeded from it; False when there is none to carry.

    Only with the project it describes: a record naming a folder that was not copied describes nothing. The record of
    what was last installed stays behind, as the installs do, so the first measurement installs. Never raises.
    """
    try:
        record = contract.read(finished)
        project = str((record or {}).get("project") or "")
        if record is None or not project or not (Path(workspace) / project).is_dir():
            return False
        target = Path(workspace) / contract.CONTRACT_FILE
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps({**record, EXISTING: True}, indent=2) + "\n", encoding="utf-8")
        return True
    except (OSError, TypeError, ValueError):
        logger.warning("Could not carry the finished run's project record", exc_info=True)
        return False


def built_on(repo_root: str | Path) -> str:
    """The folder of the project the record describes, when it was there before the run; "" otherwise."""
    found = contract.the_pack(repo_root)
    if found is None or not found[1].get(EXISTING):
        return ""
    project = str(found[1].get("project") or "")
    return project if project and (Path(repo_root) / project).is_dir() else ""


def _passes(outcome: dict[str, Any]) -> bool:
    from app.stacks.scaffold import _exit_code

    return _exit_code(outcome or {}) == 0


def _reports(project_root: Path, setup: dict[str, Any], run: Runner, project: str, label: str) -> str:
    """Why the `label` command cannot be trusted to report this project's tests; "" when it can."""
    argv, report = list(setup[f"{label}_test"]), str(setup[f"{label}_report"])
    checked = runner_check.reports_failures(
        project_root, argv, report, str(setup[f"{label}_dir"]), str(setup[f"{label}_pattern"]), run, project, label)
    if not checked.ok or checked.checked:
        return checked.problem
    # No failing test is written for this language: the command must at least report the tests the project has.
    junit.clear(project_root / report)
    run(argv, "test", project)
    parsed = junit.read(project_root / report)
    junit.clear(project_root / report)
    return "" if parsed.found and parsed.tests else f"`{' '.join(argv)}` reported no test of this project"


def _serves(project_root: Path, setup: dict[str, Any], smoke: dict[str, str], run: Runner, project: str) -> str:
    """Why the suite's fixtures do not reach the product through its own start; "" when they do."""
    report = project_root / str(setup["acceptance_report"])
    for name, text in smoke.items():
        (project_root / name).write_text(text, encoding="utf-8")
    try:
        junit.clear(report)
        outcome = run([*setup["acceptance_test"]], "test", project)
        parsed = junit.read(report)
    finally:
        for name in smoke:
            (project_root / name).unlink(missing_ok=True)
        junit.clear(report)
    from pathlib import PurePosixPath

    stems = {PurePosixPath(name).stem for name in smoke}
    answered = any(test.outcome == "passed" and any(stem in f"{test.file} {test.suite} {test.name}" for stem in stems)
                   for test in parsed.tests)
    if answered or (_passes(outcome) and parsed.passed):
        return ""
    from app.stacks.scaffold import _tail

    return f"the product did not answer a request when started by the suite's fixtures: {_tail(outcome)[-MOST_WHY:]}"


def _in_this_language(project_root: Path, suffixes: Sequence[str]) -> bool:
    from app.analysis.walk import files_under
    from app.tools.repository import IGNORED_DIRECTORIES

    return any(path.suffix in suffixes for path in files_under(project_root, IGNORED_DIRECTORIES, skip_hidden=True))


def _setup_of(source: Any, kind: str, language: str) -> dict[str, Any]:
    """The setup to record, from an `ExistingProject` or a pack: the two name their commands and folders alike."""
    return {
        EXISTING: True, "kind": kind, "language": language,
        "install": [list(argv) for argv in source.install],
        **{key: list(getattr(source, key)) for key in ("unit_test", "acceptance_test")},
        **{key: str(getattr(source, key)) for key in (
            "unit_report", "acceptance_report", "unit_dir", "acceptance_dir", "unit_pattern", "acceptance_pattern",
            "guide", "acceptance_guide")},
        "kept": {}, "kept_scripts": {}, "layer": "",
    }


def _a_project_as_it_is(project_root: Path, project: str, kind: str, language: str, run: Runner,
                        tried: list[str]) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """(setup, what the record adds) for the language's own commands, when the project proves its unit command."""
    from app.stacks.custom_setup import runner_layer
    from app.stacks.packs._existing import EXISTING as BY_LANGUAGE

    source = BY_LANGUAGE.get(language)
    if source is None or not _in_this_language(project_root, source.suffixes):
        return None
    setup = _setup_of(source, kind, language)
    extra = {"install_with": {name: list(argv) for name, argv in source.install_with.items()}}
    for argv in contract.install_commands({"install": setup["install"], **extra}, project_root):
        outcome = run(argv, "install", project)
        if not _passes(outcome) and not _passes(outcome := run(argv, "install", project)):
            from app.stacks.scaffold import _tail

            tried.append(f"`{' '.join(argv)}` failed: {_tail(outcome)[-MOST_WHY:]}")
            return None
    why = _reports(project_root, setup, run, project, "unit")
    if why:
        tried.append(why)
        return None
    layer = runner_layer(kind, language)
    setup["layer"] = layer.name if layer is not None else ""
    starts = (project_root / "start.sh").is_file()
    if kind in source.drives:
        why = _reports(project_root, setup, run, project, "acceptance")
    elif kind == "http_api" and starts and not any((project_root / name).exists() for name in source.service_files):
        for name, text in source.service_files.items():
            (project_root / name).parent.mkdir(parents=True, exist_ok=True)
            (project_root / name).write_text(text, encoding="utf-8")
        why = _serves(project_root, setup, dict(source.service_smoke), run, project)
        if why:
            for name in source.service_files:
                (project_root / name).unlink(missing_ok=True)
        else:
            setup["kept"] = dict(source.service_files)
            setup["acceptance_guide"] = source.service_guide
    else:
        why = "the suite sets up how it reaches this product"
    if why:
        tried.append(f"acceptance tests: {why}")
        setup["acceptance_test"] = []
    return setup, extra


def _the_chosen_pack_s(project_root: Path, project: str, pack: StackPack | None, run: Runner,
                       tried: list[str]) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """The chosen pack's unit command on this project, when the project proves it. Its files are not written here."""
    if pack is None:
        return None
    setup = _setup_of(pack, pack.kind, pack.language)
    setup.update(pack.commands(project), guide="", acceptance_guide="", acceptance_test=[])
    for argv in setup["install"]:
        if not _passes(run(list(argv), "install", project)):
            tried.append(f"`{' '.join(argv)}` failed")
            return None
    why = _reports(project_root, setup, run, project, "unit")
    if why:
        tried.append(why)
        return None
    return setup, {}


def set_up(
    repo_root: str | Path, project: str, *, kind: str = "", language: str = "", pack: StackPack | None = None,
    title: str = "", run: Runner | None = None,
) -> SetUp:
    """Record what the harness can measure on the existing `project`, proven on it. Never raises."""
    result = SetUp()
    try:
        if run is None:
            from app.stacks.scaffold import sandbox_runner

            run = sandbox_runner(repo_root)
        _set_up(Path(repo_root), project, kind, language, pack, title, run, result)
    except Exception as error:  # noqa: BLE001 - not measured is said, not a reason to end the run
        logger.warning("Could not set up the measurements of the existing project", exc_info=True)
        result.tried.append(f"{type(error).__name__}: {str(error)[:200]}")
    try:
        path = Path(repo_root) / NOTE_FILE
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"unit": result.unit, "acceptance": result.acceptance, "tried": result.tried}) + "\n",
                        encoding="utf-8")
    except OSError:
        logger.debug("Could not note what was tried", exc_info=True)
    return result


def _set_up(root: Path, project: str, kind: str, language: str, pack: StackPack | None, title: str, run: Runner,
            result: SetUp) -> None:
    from app.stacks.custom_setup import PROVEN_SETUP, pack_from

    project_root = root / project
    if built_on(root) == project:
        found = contract.the_pack(root)
        assert found is not None
        its_pack, record = found
        result.pack = its_pack.name
        contract.enforce(root)
        result.tried += contract.install_if_the_manifests_changed(root, run)
        why = _reports(project_root, {**{key: getattr(its_pack, key) for key in ("unit_report", "unit_dir", "unit_pattern")},
                                      "unit_test": record.get("unit_test") or []}, run, project, "unit")
        # The commands stand either way: they measured this same product in the run that made it.
        result.unit, result.acceptance = not why, bool(record.get("acceptance_test"))
        if why:
            result.tried.append(why)
        result.said = ("the record of the run that built it is carried over"
                       + ("" if not why else "; its unit command did not prove itself here yet"))
        return
    proven = (_a_project_as_it_is(project_root, project, kind, language, run, result.tried)
              or _the_chosen_pack_s(project_root, project, pack, run, result.tried))
    if proven is None:
        result.said = "no unit test command could be proven on it, so the harness does not measure its unit tests"
        return
    setup, extra = proven
    made = pack_from({"pack": PROVEN_SETUP, "setup": setup})
    if made is None:
        result.tried.append("the proven commands could not be recorded")
        return
    contract.write(root, made, project, title or project, extra={"setup": setup, EXISTING: True, **extra})
    contract.installed(root)
    result.pack, result.unit, result.acceptance = PROVEN_SETUP, True, bool(setup["acceptance_test"])
    result.said = (f"its unit tests run with `{' '.join(setup['unit_test'])}`, proven on the project; "
                   + ("the suite starts the product itself, on an empty data folder" if setup["kept"] else
                      "the suite runs on the same runner" if setup["acceptance_test"] else
                      "the acceptance suite declares its own command"))


def adopt_the_suite_s_command(repo_root: str | Path, declared: tuple[list[str], str, str] | None) -> None:
    """Put the command a locked suite declared into the record that had none, for every reader of it: the release, the
    probes, the file-by-file run. The suite's own declaration stays the one that counts. Never raises."""
    try:
        found = contract.the_pack(repo_root)
        if declared is None or found is None or not contract.found_as_it_is(found[1]) or contract.runs_the_suite(*found):
            return
        record = found[1]
        argv, report, _project = declared
        its = {"acceptance_test": list(argv), "acceptance_report": report}
        record = {**record, **its, "setup": {**record["setup"], **its}, contract.SUITE_DECLARED: True}
        (Path(repo_root) / contract.CONTRACT_FILE).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    except Exception:  # noqa: BLE001 - the suite runs as it declares, recorded here or not
        logger.debug("Could not record the suite's own command", exc_info=True)


def gap(repo_root: str | Path) -> str:
    """The release gap of an existing project whose unit tests the harness has no proven command for; "" otherwise."""
    try:
        from app.acceptance.regression_contract import seeded

        record = contract.read(repo_root) or {}
        if not seeded(repo_root) or record.get("unit_test"):
            return ""
        try:
            tried = json.loads((Path(repo_root) / NOTE_FILE).read_text(encoding="utf-8")).get("tried") or []
        except (OSError, ValueError, AttributeError):
            tried = []
        why = "; ".join(" ".join(str(line).split())[:MOST_WHY] for line in tried[:3])
        return ("The harness did not run the product's unit tests: no unit test command could be proven on this "
                "existing project" + (f" ({why})" if why else "") + ".")
    except Exception:  # noqa: BLE001 - the release says nothing it cannot read
        logger.debug("Could not read what was measured", exc_info=True)
        return ""


__all__ = ["EXISTING", "adopt_the_suite_s_command", "NOTE_FILE", "SetUp", "built_on", "carry", "gap", "set_up"]
