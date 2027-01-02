"""A stack no pack covers, set up by an agent and proven by the harness.

A pack is a setup known to work: files, an install and two smoke tests run
through the commands every later stage uses. A stack with no pack (Nuxt,
SvelteKit, Ktor, Quarkus ...) used to start with no setup at all, and its
runners were set up piecemeal by whichever stage needed one first - the
setting where 63% of measured defects were about tests and their setup.

Here a setup stage creates the project with the framework's own generator,
adds a unit runner and an acceptance runner that write JUnit XML and one smoke
test for each, and declares it all in `<project>/stack-setup.json`. The harness
then does exactly what it does for a pack: runs the install, runs each smoke
test through the declared command, reads each report. Only a setup that passes
is recorded - as a contract like a pack's, with the runner configuration it
proved kept as it was proven - so every later stage, gate and suite run treats
it the way it treats a pack. One that does not pass is sent back once with what
failed, and then left to the agents as before.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import logging
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from types import SimpleNamespace
from typing import Any, Sequence

from app.acceptance import junit
from app.stacks import KINDS, StackPack, product_kind
from app.stacks import contract
from app.stacks.languages import BUILT_BY_NAME, NOT_THE_PRODUCT
from app.stacks.scaffold import Runner, ScaffoldResult, _step, sandbox_runner, where_it_failed

logger = logging.getLogger(__name__)

#: The name a proven setup's contract is recorded under.
PROVEN_SETUP = "proven-setup"
#: The file the setup stage writes in the project directory.
DECLARATION_FILE = "stack-setup.json"
#: How many times the setup stage is run before the setup is left to the agents.
ATTEMPTS = 2
#: The longest guide text kept from a declaration.
MAX_GUIDE = 1_500

#: Manifests that mean a project is already set up - a seeded codebase.
_MANIFESTS = (
    "package.json", "pyproject.toml", "requirements.txt", "setup.py", "go.mod", "Cargo.toml",
    "pom.xml", "build.gradle", "build.gradle.kts", "Gemfile", "composer.json", "mix.exs",
    "deno.json",
)

#: How an acceptance test meets each kind of product.
_MEETS = {
    "browser_app": "it opens the page in a real browser and acts on it as a person would",
    "fullstack": "it opens the page in a real browser, served with its own service running",
    "http_api": "it starts the service and sends it HTTP requests",
    "cli": "it runs the built program as a process and reads its output and exit code",
    "library": "it imports the library through its public interface only",
}


def enabled() -> bool:
    import os

    return os.environ.get("CUSTOM_STACK_SETUP", "true").strip().lower() not in {"0", "false", "no", "off"}


#: What a seeded product with no manifest is known to run by. Not stylesheets or headers, which run nothing.
_RUNNABLE_SUFFIXES = frozenset({
    ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".py", ".rb", ".go", ".rs", ".java", ".kt", ".scala", ".swift",
    ".php", ".c", ".cc", ".cpp", ".cs", ".ex", ".exs", ".lua", ".pl", ".sh", ".html", ".htm",
})


def _holds_runnable_code(project_root: Path) -> bool:
    from app.analysis.walk import files_under
    from app.tools.repository import IGNORED_DIRECTORIES

    return any(
        path.suffix.lower() in _RUNNABLE_SUFFIXES
        for path in files_under(project_root, IGNORED_DIRECTORIES, skip_hidden=True)
    )


def already_set_up(project_root: Path) -> bool:
    """Whether the project is built on as it is: it has a manifest, or it is a seeded product with code.

    A product runs without a manifest (a standard-library service and its
    launcher), and the setup stage would spend its calls on a project that
    already works. Only for a seed: the same files in a run that started empty
    are a setup stage's unfinished work. The setup's test commands are then not
    recorded, so the acceptance suite declares its own (`suite.DECLARED_COMMAND_FILE`)
    and installs are the agents', as for a seed with a manifest.
    """
    from app.acceptance.regression_contract import seeded

    return (
        any((project_root / name).exists() for name in _MANIFESTS)
        or any(project_root.glob("*.csproj"))
        or (seeded(project_root.parent) and _holds_runnable_code(project_root))
    )


def _stack_line(stack: Any) -> str:
    parts = [
        f"{label} {value}"
        for label, attribute in (
            ("language", "language"), ("framework", "framework"),
            ("frontend", "frontend_framework"), ("testing", "testing_framework"),
        )
        if (value := str(getattr(stack, attribute, "") or "").strip())
    ]
    return ", ".join(parts) or "the chosen stack"


#: The specification's sections the setup is made to agree with.
_SPECIFICATION_FOR_THE_SETUP = (
    ("file_plan", "Files"), ("testing", "Testing"), ("configuration", "Configuration"),
    ("library_usage", "Library calls"),
)
#: The most of the specification the setup request carries.
MOST_SPECIFICATION_CHARACTERS = 12_000


#: On a runner layer the files and testing are the layer's; the setup stage reads only what the framework needs to know.
_SPECIFICATION_FOR_A_LAYER = (("configuration", "Configuration"), ("library_usage", "Library calls"))


def what_the_specification_sets_up(specification: Any, on_a_layer: bool = False) -> str:
    """The specification's files, testing, configuration and library calls, as the setup stage reads them.

    On a layer only its configuration and library calls (HR2.SS.2): the request ran to 89-99k characters for four
    files, and one layered stage wrote the product from the file plan it was shown.
    """
    blocks = []
    for field, heading in (_SPECIFICATION_FOR_A_LAYER if on_a_layer else _SPECIFICATION_FOR_THE_SETUP):
        entries = [str(entry).strip() for entry in getattr(specification, field, None) or [] if str(entry).strip()]
        if entries:
            blocks.append(f"{heading}:\n" + "\n".join(f"- {entry}" for entry in entries))
    text = "\n\n".join(blocks)
    if len(text) > MOST_SPECIFICATION_CHARACTERS:
        text = text[:MOST_SPECIFICATION_CHARACTERS] + "\n... (the rest is in /docs/technical_specification.md)"
    return text


def _a_layer_named(name: Any) -> str:
    """`name` when it is a pack that names its framework files, else "": an unknown layer is a hand-written setup."""
    from app.stacks import pack_named

    pack = pack_named(str(name or ""))
    return pack.name if pack is not None and pack.framework_files else ""


def runner_layer(kind: str, language: str) -> StackPack | None:
    """The pack whose runner layer a stack of `kind` and `language` no pack covers is set up on; None if none has one.

    The first pack of that kind and language that names its framework files (SF.2): its install, test commands,
    report paths and kept test configuration hold for any framework of its language; only those files differ.
    """
    from app.stacks.packs import ALL_PACKS

    kind, language = str(kind or "").strip().lower(), str(language or "").strip().lower()
    if not kind or not language:
        return None
    return next((pack for pack in ALL_PACKS
                 if pack.kind == kind and pack.language == language and pack.framework_files), None)


def write_runner_layer(project_root: Path, pack: StackPack, project: str, title: str) -> dict[str, str]:
    """Write `pack`'s runner layer and the setup's declaration; return the framework files left to write, with their job.

    The layer is every file and smoke test of the pack but its framework's own; the declaration is the pack's own
    commands, report paths, test folders and kept files, so nothing the agent writes can get those wrong (SF.2).
    """
    from app.stacks import python_package_name

    package = python_package_name(project)
    framework = {pack.filled(path, project, title, package): pack.filled(what, project, title, package)
                 for path, what in pack.framework_files.items()}
    for template in (pack.files, pack.smoke_files):
        for path, text in template.items():
            where = pack.filled(path, project, title, package)
            if where in framework:
                continue
            target = project_root / where
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(pack.filled(text, project, title, package), encoding="utf-8")
    commands = pack.commands(project, package)
    declaration = {
        "kind": pack.kind,
        "install": commands["install"],
        "unit_test": commands["unit_test"],
        "unit_report": pack.unit_report,
        "unit_dir": pack.unit_dir,
        "unit_pattern": pack.unit_pattern,
        "acceptance_test": commands["acceptance_test"],
        "acceptance_report": pack.acceptance_report,
        "acceptance_dir": pack.acceptance_dir,
        "acceptance_pattern": pack.acceptance_pattern,
        "kept_files": [pack.filled(path, project, title, package) for path in pack.kept_files],
        "smoke_files": [pack.filled(path, project, title, package) for path in pack.smoke_files],
        "acceptance_guide": pack.filled(pack.acceptance_guide, project, title, package)[:MAX_GUIDE],
        # Which pack's runners this is: its proven pack keeps that pack's checks (SF.1).
        "layer": pack.name,
    }
    (project_root / DECLARATION_FILE).write_text(json.dumps(declaration, indent=2) + "\n", encoding="utf-8")
    return framework


def noted(result: Any, *, replayed: bool = False, set_aside: str = "") -> None:
    """One `setup` transcript record for a proof: replayed or written, the level it reached, its problem (HR2.SS.4).

    A replayed setup that failed left no decision, no transcript record and no log kept - three set-asides were
    found only by the library's `failed/` folder. Never raises.
    """
    try:
        from app.observability.log_context import _TASK_RUN, _from_the_graph
        from app.observability.transcript import record

        run, _ = _from_the_graph()
        record(str(run or _TASK_RUN.get() or "") or None, "scaffold", "setup",
               source="replayed" if replayed else "written", ok=bool(getattr(result, "ok", False)),
               level=str(getattr(result, "level", "") or "none"), problem=str(getattr(result, "problem", "") or "")[:400],
               set_aside=set_aside)
    except Exception:  # noqa: BLE001 - a record must never cost the setup
        logger.debug("Could not record the setup's proof", exc_info=True)


def record_the_setup_s_scope(root: Path, project: str, layer_files: dict[str, str] | None) -> None:
    """The files a layered setup stage is asked for, kept for `SETUP_SCOPE_GUARD`; cleared when there is no layer."""
    from app.tools.repository import SETUP_SCOPE_FILE

    path = Path(root) / SETUP_SCOPE_FILE
    try:
        if not layer_files:
            path.unlink(missing_ok=True)
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"project": project, "files": sorted(layer_files)}), encoding="utf-8")
    except OSError:
        logger.debug("Could not record the setup's scope", exc_info=True)


def layered_setup(project_root: Path, stack: Any, kind: str, project: str, title: str, *, write: bool) -> dict[str, str] | None:
    """The framework files left to the setup stage when a runner layer covers this stack; None when none does.

    Written once, on the first attempt (`write`); a later attempt keeps what the first wrote and is asked for the
    same files again.
    """
    layer = runner_layer(kind, str(getattr(stack, "language", "") or ""))
    if layer is None:
        return None
    if write:
        return write_runner_layer(project_root, layer, project, title)
    from app.stacks import python_package_name

    package = python_package_name(project)
    return {layer.filled(path, project, title, package): layer.filled(what, project, title, package)
            for path, what in layer.framework_files.items()}


def draft_declaration(stack: Any, kind: str, project: str) -> dict[str, Any] | None:
    """The harness's own first `stack-setup.json` for a stack no pack covers, or None when no pack is of its kind
    (plan PA.11).

    Measured on one medium run: the custom setup stage spent 96 minutes and 193 calls and its declaration was never
    written, though the request asked for it first. Most of it the harness already knows: the packs of the stack's
    language say how its unit tests are installed, run and reported, and the packs of its kind how an acceptance test
    meets such a product. A pack of both is taken whole; else the unit side from the language's and the acceptance
    side from the kind's; with no pack of its language, the unit side is left empty. Left for the stage: the files to
    keep, the guides, and whatever this framework does differently.
    """
    import fnmatch

    from app.stacks import python_package_name
    from app.stacks.packs import ALL_PACKS

    language = _the_language(stack)
    same_language = [pack for pack in ALL_PACKS if language and pack.language == language]
    same_kind = [pack for pack in ALL_PACKS if kind and pack.kind == kind]
    both = [pack for pack in same_language if pack.kind == kind]
    unit = (both or same_language or [None])[0]
    acceptance = (both or same_kind or [None])[0]
    if acceptance is None:
        return None
    package = python_package_name(project)
    install: list[list[str]] = []
    for pack in [unit, acceptance] if unit is not None and unit is not acceptance else [acceptance]:
        for argv in pack.commands(project, package)["install"]:
            if argv not in install:
                install.append(argv)

    def smoke(pack: StackPack, folder: str, pattern: str) -> str:
        filled = [pack.filled(path, project, project, package) for path in pack.smoke_files]
        return next((path for path in filled if fnmatch.fnmatch(PurePosixPath(path).name, pattern)
                     and (folder in (".", "") or path.startswith(folder.rstrip("/") + "/"))), "")

    # No pack of its language: the unit side is the stage's to write, the rest stands.
    return {
        "kind": kind or acceptance.kind,
        "install": install,
        "unit_test": unit.commands(project, package)["unit_test"] if unit else [],
        "unit_report": unit.unit_report if unit else "",
        "unit_dir": unit.unit_dir if unit else "",
        "unit_pattern": unit.unit_pattern if unit else "",
        "acceptance_test": acceptance.commands(project, package)["acceptance_test"],
        "acceptance_report": acceptance.acceptance_report,
        "acceptance_dir": acceptance.acceptance_dir,
        "acceptance_pattern": acceptance.acceptance_pattern,
        "kept_files": [],
        "smoke_files": [name for name in (smoke(unit, unit.unit_dir, unit.unit_pattern) if unit else "",
                                          smoke(acceptance, acceptance.acceptance_dir, acceptance.acceptance_pattern))
                        if name],
        "guide": "",
        "acceptance_guide": "",
    }


def write_draft_declaration(project_root: Path, stack: Any, kind: str, project: str) -> bool:
    """Write `draft_declaration` as the project's `stack-setup.json` when none is there; whether it was written."""
    target = Path(project_root) / DECLARATION_FILE
    if target.exists():
        return False
    draft = draft_declaration(stack, kind, project)
    if draft is None:
        return False
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(draft, indent=2) + "\n", encoding="utf-8")
    except OSError:
        logger.debug("Could not write the draft declaration", exc_info=True)
        return False
    return True


def build_setup_request(
    project: str, stack: Any, kind: str, problem: str = "", specification: Any = None,
    layer_files: dict[str, str] | None = None, drafted: bool = False, repo_root: Any = None,
) -> dict[str, Any]:
    """What the setup stage is asked to do.

    With the specification's files, testing and configuration: the product is
    built from that document, so the setup uses the names it gives. Measured on
    one run: the specification planned one test runner configuration file and
    the setup created two others under names of its own, so every builder was
    handed a layout that was not the project's.
    """
    meets = _MEETS.get(kind, "it exercises the product the way its user meets it")
    planned = what_the_specification_sets_up(specification, on_a_layer=bool(layer_files)) if specification is not None else ""
    planned = (
        "\n--- What the specification already decided ---\n"
        "The product is built from this. Where it names a manifest, a runner configuration "
        "file, a test directory, a test command, a module system or a dependency version, set "
        "the project up with exactly that; decide only what it leaves open.\n" + planned + "\n"
        if planned else ""
    )
    again = (
        f"\n--- The last setup was not proven ---\n{problem}\nFix what failed, keep what works, "
        "run both smoke tests again through the declared commands, and update the declaration.\n"
        if problem else ""
    )
    from app.agents.environment_contract import the_setup_facts

    facts = "\n" + the_setup_facts(repo_root)
    if layer_files:
        wanted = "\n".join(f"- `{project}/{path}`: {what}" for path, what in layer_files.items())
        text = f"""--- Set up the project's framework: its runners are already set up ---
No ready-made setup exists for this stack ({_stack_line(stack)}), so `{project}/` is set up on its language's
runners: the install into the project's `.venv`, the unit and acceptance test runners with their reports, the
acceptance suite's configuration, an acceptance smoke test, and `{project}/{DECLARATION_FILE}`.
Leave those as they are: the harness proves the setup by running exactly the commands that file declares.

Write only these files, for this stack's own framework, so both smoke tests pass:
{wanted}

Ask `look_up_package` for the framework's current version, and `read_docs` for how it serves a route. You may run the
declared install and both smoke tests through the declared commands to check your files; then answer. Build nothing of
the product beyond what the smoke tests need: the sprints build the rest.
{facts}{planned}{again}"""
        return {"messages": [{"role": "user", "content": text}]}
    first = (
        f"The harness has already written `{project}/{DECLARATION_FILE}`: a draft from the stack chosen and the\n"
        "ready-made setups of its language and its kind. Read it first. Keep what fits this stack, correct what\n"
        "does not, and fill in what it leaves empty (`kept_files`, the guides) as you go. The harness proves the\n"
        "setup from that file alone."
        if drafted else
        f"First, before anything else, write `{project}/{DECLARATION_FILE}` (its shape is in step 4) with\n"
        "the commands you intend to use, and keep it current as you go. The harness proves the setup from\n"
        "that file alone: a setup that runs out of calls before writing it is started again from nothing."
    )
    text = f"""--- Set up the project so its tests already run ---
No ready-made setup exists for this stack ({_stack_line(stack)}). Before anything of the
product is built, set up `{project}/` so that a unit test and an acceptance test both run.

{first}

1. Create the project in `{project}/` with the framework's own project generator where it has
   one, answering its questions with flags so it never waits for input. Before choosing a
   version, ask `look_up_package` what is current and which runtime it needs; where that is
   not the runtime this environment has, ask for it with `use_runtime` first. Read how the
   generator and the runners are set up today with `read_docs`.
2. Add a unit test runner and an acceptance test runner, each writing a JUnit XML report.
   An acceptance test meets this product the way its user does: {meets}. Any server the
   acceptance runner needs is started by the runner's own configuration; never start one
   yourself.
3. Write exactly one unit smoke test and one acceptance smoke test that pass on the project
   as generated, and run each through the command you will declare until it passes. A smoke
   test asks only that the project starts and answers at all (a health answer, a help text,
   an empty page), never for a behaviour the brief describes: the sprints write those. Each
   declared command runs every test of its kind - its test directory, never the smoke test's
   file or name - because the harness removes the smoke tests itself after it has proven the
   setup: leave them in place, the proof runs them.
4. Bring `{project}/{DECLARATION_FILE}` up to date with what you ran, every path relative to `{project}/`:
   {{
     "kind": "{kind or 'one of ' + ', '.join(KINDS)}",
     "install": [["<program>", "<argument>", ...]],
     "build": ["<program>", "<argument>", ...],
     "unit_test": ["<program>", "<argument>", ...],
     "unit_report": "<where the unit runner writes JUnit XML>",
     "unit_dir": "<directory unit tests live in>",
     "unit_pattern": "<file name pattern of a unit test, e.g. *.test.ts>",
     "acceptance_test": ["<program>", "<argument>", ...],
     "acceptance_report": "<where the acceptance runner writes JUnit XML>",
     "acceptance_dir": "<directory of its own for acceptance tests>",
     "acceptance_pattern": "<file name pattern of an acceptance test>",
     "kept_files": ["<runner configuration files the two commands depend on>"],
     "smoke_files": ["<the unit smoke test>", "<the acceptance smoke test>"],
     "guide": "<how a unit test is written and run here, in a few sentences>",
     "acceptance_guide": "<how an acceptance test drives the product, in a few sentences>"
   }}

`build` is the command that compiles or builds the project before it runs, when it is built
at all; leave it out when nothing is. Build nothing of the product itself: write only the
smallest app the two smoke tests need, because the sprints build the rest, where it is
reviewed. The harness then
runs the install, the build and both smoke tests through exactly these commands; a setup whose smoke tests pass is kept as the project's
test setup for the rest of the run, and the smoke tests are removed.
{facts}{planned}{again}"""
    return {"messages": [{"role": "user", "content": text}]}


@dataclass
class Declaration:
    kind: str
    install: tuple[tuple[str, ...], ...]
    unit_test: tuple[str, ...]
    unit_report: str
    unit_dir: str
    unit_pattern: str
    acceptance_test: tuple[str, ...]
    acceptance_report: str
    acceptance_dir: str
    acceptance_pattern: str
    kept_files: tuple[str, ...]
    smoke_files: tuple[str, ...]
    guide: str
    acceptance_guide: str
    #: The command that builds the project before it runs, when it has one.
    build: tuple[str, ...] = ()
    #: The pack whose runner layer the setup was made on (SF.2); "" for a setup written by hand.
    layer: str = ""
    #: Files declared under `kept_files` that are the product's own code: the setup's starting code, never kept
    #: (`the_product_s_own_code`, LF.2139).
    product_files: tuple[str, ...] = ()


def _inside(path: Any) -> str | None:
    """`path` as a clean project-relative path, or None if it is not one."""
    if not isinstance(path, str) or not path.strip():
        return None
    clean = PurePosixPath(path.strip().replace("\\", "/"))
    if clean.is_absolute() or ".." in clean.parts:
        return None
    text = str(clean)
    return None if text in {".", ""} else text


def _argv(value: Any) -> tuple[str, ...] | None:
    # A command written as one string - `"npm test"`, `["node --test 'tests/*.test.ts'"]` -
    # is that command's words. One local model's setup declared every command so.
    if isinstance(value, str) and value.strip():
        value = [value]
    # One command wrapped as a list of commands: `[["node", "--test", ...]]`.
    if isinstance(value, list) and len(value) == 1 and isinstance(value[0], list):
        value = value[0]
    if isinstance(value, list) and len(value) == 1 and isinstance(value[0], str) and " " in value[0].strip():
        try:
            value = shlex.split(value[0])
        except ValueError:
            return None
    if isinstance(value, list) and value and all(isinstance(part, str) and part for part in value):
        return tuple(value)
    return None


def _inside_the_project(argv: tuple[str, ...] | None, project_root: Path) -> tuple[str, ...] | None:
    """`argv` with a leading project folder dropped from each path: declared commands run inside the project.

    Measured on a custom-stack baseline: `./notes-api/.venv/bin/pip install -e ./notes-api`, run inside `notes-api/`,
    became `notes-api/notes-api/...` and the setup was left to the agents. A folder of that name that exists inside
    the project - a package named like it - is left as written.
    """
    if not argv:
        return argv
    name = project_root.name
    fixed = []
    for token in argv:
        plain = str(token)
        for prefix in (f"./{name}/", f"{name}/"):
            rest = plain[len(prefix):]
            if plain.startswith(prefix) and not (project_root / name).is_dir():
                plain = rest or "."
                break
        if plain in (f"./{name}", name) and not (project_root / name).is_dir():
            plain = "."
        fixed.append(plain)
    return tuple(fixed)


def _commands(value: Any) -> tuple[tuple[str, ...] | None, ...]:
    """`install` as commands: a list of commands, or one command, or each string one command."""
    if isinstance(value, str):
        return (_argv(value),)
    if not isinstance(value, list):
        return (None,)
    if value and all(isinstance(item, str) for item in value):
        if any(" " in item.strip() for item in value):
            return tuple(_argv(item) for item in value)
        return (_argv(value),)
    return tuple(_argv(item) for item in value)


def _in_this_project(path: Any, project_root: Path) -> str | None:
    """`path` relative to the project, a leading project directory name taken off."""
    if isinstance(path, str):
        cleaned = path.strip().replace("\\", "/").lstrip("./")
        prefix = project_root.name + "/"
        if cleaned.startswith(prefix):
            path = cleaned[len(prefix):]
    return _inside(path)


#: What a declaration's `unit_dir` says for tests that sit beside the code: as a pack declares it.
BESIDE_THE_CODE = "."


def _the_project_itself(path: Any, project_root: Path) -> bool:
    """Whether `path` names the project's own folder: `.`, `./`, or its name, however written."""
    if not isinstance(path, str):
        return False
    cleaned = path.strip().replace("\\", "/").rstrip("/").removeprefix("./")
    return cleaned in {".", project_root.name}


def read_declaration(project_root: Path, fallback_kind: str = "") -> tuple[Declaration | None, str]:
    """The declaration, or (None, what is wrong with it)."""
    where = project_root / DECLARATION_FILE
    try:
        text = where.read_text(encoding="utf-8")
    except OSError:
        return None, f"`{DECLARATION_FILE}` was not written in `{project_root.name}/`."
    return _declared(text, project_root, fallback_kind, files_written=True)


def problems_with(text: str, project_root: Path) -> str:
    """What makes a declaration about to be written unusable; "" if nothing.

    Checked as it is written, so the stage fixes it in the conversation it is
    in. Measured on one run: the setup stage's second attempt declared one
    directory for both kinds of test, learned so only after it had answered,
    and the setup was left to the agents. The files it names may come after
    it, so they are not required to exist yet.
    """
    return _declared(text, project_root, "", files_written=False)[1]


#: Folders no runner's tests live in: dependencies, builds, the runners' own output.
_NOT_THE_PROJECT_S_TESTS = frozenset({
    "node_modules", ".venv", "venv", "dist", "build", "target", "coverage", "__pycache__",
    "test-results", "playwright-report",
})


def _within(name: str, directory: str) -> bool:
    folder = directory.strip("/")
    if folder == BESIDE_THE_CODE:
        return True
    return bool(folder) and (name == folder or name.startswith(folder + "/"))


def _tests_the_runners_never_collect(
    project_root: Path, paths: dict[str, Any], patterns: dict[str, str], smoke: list[Any],
) -> list[str]:
    """Problems for a smoke test outside its runner's directory, and for any test file no runner collects.

    Measured on one run: the setup wrote a unit test outside the declared unit
    directory. The unit runner matched nothing and wrote no report, the file was
    cleared at release as a throwaway, and the product shipped with no unit test.
    """
    from fnmatch import fnmatch

    unit_dir, acceptance_dir = str(paths.get("unit_dir") or ""), str(paths.get("acceptance_dir") or "")
    unit_pattern, acceptance_pattern = patterns.get("unit_pattern", ""), patterns.get("acceptance_pattern", "")
    problems: list[str] = []
    named = [name for name in smoke if name]
    if named and unit_dir and not (_within(named[0], unit_dir) and fnmatch(PurePosixPath(named[0]).name, unit_pattern)):
        problems.append(
            f"the unit smoke test `{named[0]}` must sit in `{unit_dir}` and match `{unit_pattern}`, "
            "where the unit runner collects it"
        )
    if len(named) > 1 and acceptance_dir and not _within(named[1], acceptance_dir):
        problems.append(f"the acceptance smoke test `{named[1]}` must sit in `{acceptance_dir}`")
    stray: list[str] = []
    for directory, subdirectories, files in os.walk(project_root):
        subdirectories[:] = [d for d in subdirectories if d not in _NOT_THE_PROJECT_S_TESTS and not d.startswith(".")]
        for file_name in files:
            relative = (Path(directory) / file_name).relative_to(project_root).as_posix()
            # Unit tests beside the code: only what the unit pattern names is the unit runner's.
            collected = unit_dir != BESIDE_THE_CODE or fnmatch(file_name, unit_pattern)
            if (collected and _within(relative, unit_dir)) or _within(relative, acceptance_dir):
                continue
            if any(p and fnmatch(file_name, p) for p in (unit_pattern, acceptance_pattern)):
                stray.append(relative)
    if stray:
        problems.append(
            "these test files sit outside both declared test directories, so no runner ever runs "
            "them: " + ", ".join(f"`{name}`" for name in sorted(stray)[:5])
            + "; move each into the directory of its runner, or remove it"
        )
    return problems


def _declared(text: str, project_root: Path, fallback_kind: str, *, files_written: bool) -> tuple[Declaration | None, str]:
    try:
        data = json.loads(text)
    except ValueError as exc:
        return None, f"`{DECLARATION_FILE}` is not valid JSON: {exc}."
    if not isinstance(data, dict):
        return None, f"`{DECLARATION_FILE}` must hold one JSON object."
    problems: list[str] = []
    install = tuple(_inside_the_project(argv, project_root) for argv in _commands(data.get("install") or []))
    if any(argv is None for argv in install):
        problems.append("`install` must be a list of commands, each a list of strings")
    commands = {key: _inside_the_project(_argv(data.get(key)), project_root) for key in ("unit_test", "acceptance_test")}
    problems += [f"`{key}` must be a command: a list of strings" for key, argv in commands.items() if argv is None]
    paths = {
        key: _in_this_project(data.get(key), project_root)
        for key in ("unit_report", "unit_dir", "acceptance_report", "acceptance_dir")
    }
    # Tests beside the code are how packs declare them too. Measured on one run: `.` and the project's own name were
    # refused seven times as not "inside the project", and the setup was left to the agents.
    if _the_project_itself(data.get("unit_dir"), project_root):
        paths["unit_dir"] = BESIDE_THE_CODE
    for key, path in paths.items():
        if path is not None:
            continue
        if key == "acceptance_dir" and _the_project_itself(data.get(key), project_root):
            problems.append("`acceptance_dir` names the project itself: acceptance tests need a folder of their own in it, such as `acceptance`")
        else:
            problems.append(f"`{key}` must be a path inside the project")
    patterns = {key: str(data.get(key) or "").strip() for key in ("unit_pattern", "acceptance_pattern")}
    problems += [f"`{key}` must name a file pattern" for key, value in patterns.items() if not value or "/" in value]
    # A pattern is not a file the harness can keep - and `src/**/*.ts` would
    # keep the product's own code from every stage after this one.
    kept = [_in_this_project(name, project_root) for name in data.get("kept_files") or []
            if not (isinstance(name, str) and any(mark in name for mark in "*?["))]
    # A test's id (`test_main.py::test_save`) names the file it is in: measured, one read as a missing file and marked
    # a product at full hidden marks non-deliverable.
    smoke = [
        _in_this_project(name.split("::")[0] if isinstance(name, str) else name, project_root)
        for name in data.get("smoke_files") or []
    ]
    # A test command runs every test of its kind. Measured on the first custom-stack baseline: both commands named the
    # smoke test (`tests/test_store.py::test_store_smoke`); the proof passed with only the smoke tests there, the
    # contract kept the commands for every round, the smoke tests were removed - and no later test would have run.
    smoke_names = {name for name in smoke if name}
    for key, argv in commands.items():
        for token in argv or ():
            plain = str(token).split("::")[0].removeprefix("./")
            if "::" in str(token) or plain in smoke_names:
                problems.append(
                    f"`{key}` runs only `{token}`: it must run every test of its kind - name its test directory (or "
                    "let the runner find them) - since the smoke tests are removed once the setup is proven and the "
                    "sprints' tests must run through this same command"
                )
                break
    if any(name is None for name in kept):
        problems.append("every `kept_files` entry must be a path inside the project")
    if len(smoke) < 2 or any(name is None for name in smoke):
        problems.append("`smoke_files` must list the unit and the acceptance smoke test")
    wanted = [name for name in [*kept, *smoke] if name] if files_written else []
    # A folder is not a file the harness can keep, whether or not it exists: measured, a setup listed
    # `node_modules` under `kept_files`, the message said it "does not exist", the setup ran the install
    # to make it, and the same message came back - twice, the setup was left to the agents.
    folders = [name for name in wanted if (project_root / name).is_dir()]
    missing = [name for name in wanted if not (project_root / name).exists()]
    if folders:
        problems.append(
            "these declared entries are folders, and `kept_files` and `smoke_files` list files: "
            + ", ".join(f"`{name}`" for name in folders)
            + " - name the files you want kept, or leave the folder out (what `install` makes is made again)"
        )
    if missing:
        problems.append("these declared files do not exist: " + ", ".join(f"`{name}`" for name in missing))
    kind = str(data.get("kind") or "").strip().lower().replace("-", "_")
    if kind not in KINDS:
        kind = fallback_kind
    if kind not in KINDS and (files_written or data.get("kind")):
        problems.append(f"`kind` must be one of {', '.join(KINDS)}")
    build = _argv(data.get("build")) if data.get("build") else ()
    if build is None:
        problems.append("`build` must be one command, a list of strings")
    if paths.get("acceptance_dir") and paths.get("acceptance_dir") == paths.get("unit_dir"):
        problems.append("acceptance tests need a directory of their own, apart from the unit tests")
    if files_written and not problems:
        problems += _tests_the_runners_never_collect(project_root, paths, patterns, smoke)
    if problems:
        return None, f"`{DECLARATION_FILE}` cannot be used: " + "; ".join(problems) + "."
    # The product's own code declared as kept is the setup's starting code, the sprints' to change (LF.2139).
    product = the_product_s_own_code(
        [name for name in kept if name],
        {**paths, **patterns, "install": [list(argv) for argv in install if argv], "build": list(build or ()),
         **{key: list(argv or ()) for key, argv in commands.items()}, "layer": _a_layer_named(data.get("layer")),
         "kept_scripts": _scripts_the_commands_run(project_root, [commands["unit_test"] or (),
                                                                  commands["acceptance_test"] or ()])},
    )
    return Declaration(
        kind=kind,
        install=tuple(argv for argv in install if argv),
        unit_test=commands["unit_test"] or (),
        unit_report=paths["unit_report"] or "",
        unit_dir=paths["unit_dir"] or "",
        unit_pattern=patterns["unit_pattern"],
        acceptance_test=commands["acceptance_test"] or (),
        acceptance_report=paths["acceptance_report"] or "",
        acceptance_dir=paths["acceptance_dir"] or "",
        acceptance_pattern=patterns["acceptance_pattern"],
        kept_files=tuple(name for name in kept if name and name not in product),
        product_files=tuple(product),
        smoke_files=tuple(name for name in smoke if name),
        guide=str(data.get("guide") or "")[:MAX_GUIDE],
        acceptance_guide=str(data.get("acceptance_guide") or "")[:MAX_GUIDE],
        build=build or (),
        layer=_a_layer_named(data.get("layer")),
    ), ""


#: How a package manager names the manifest script a command runs: `npm test`,
#: `npm run test:e2e`, `yarn test`, `pnpm run unit`.
_RUNS_A_SCRIPT = re.compile(r"^(?:npm|yarn|pnpm)$")


def _scripts_the_commands_run(project_root: Path, commands: Sequence[Sequence[str]]) -> dict[str, str]:
    """The manifest scripts the declared commands run, as they were when proven."""
    try:
        scripts = json.loads((project_root / "package.json").read_text(encoding="utf-8")).get("scripts") or {}
    except (OSError, ValueError, AttributeError):
        return {}
    named: dict[str, str] = {}
    for argv in commands:
        if len(argv) < 2 or not _RUNS_A_SCRIPT.match(Path(argv[0]).name):
            continue
        name = argv[2] if argv[1] in {"run", "run-script"} and len(argv) > 2 else argv[1]
        if isinstance(scripts.get(name), str):
            named[name] = scripts[name]
    return named


def _the_language(stack: Any) -> str:
    """The language the stack names first, else one its frameworks are written in, or ""."""
    from app.stacks import _LANGUAGE_NAMES, _languages

    text = str(getattr(stack, "language", "") or "").lower()
    named = sorted(
        (match.start(), name) for name, pattern in _LANGUAGE_NAMES.items() if (match := pattern.search(text))
    )
    if named:
        return named[0][1]
    return min(_languages(stack), default="")


#: The setup's own code shown to the builders: short files, at most two, so the request stays small.
PROVEN_CODE_LINES = 30
_PROVEN_CODE_SUFFIXES = (".ts", ".mts", ".js", ".mjs", ".cjs", ".py", ".go", ".rs", ".java", ".kt", ".cs", ".rb", ".php",
                         ".ex", ".exs")
MIN_PROVEN_CODE_LINES = 3
#: The harness's own scratch files for a command's inline code (`tmp-inline-<hash>.py`): never the product's.
_SCRATCH = "tmp-inline-"
_A_COMMENT_LINE = re.compile(r"^\s*(#|//|/\*|\*|--)")


def _code_of(text: str) -> list[str]:
    """The lines of `text` that are code: not blank, not a comment, not part of a Python docstring."""
    lines: list[str] = []
    closing = ""
    for line in text.splitlines():
        stripped = line.strip()
        if closing:
            if closing in stripped:
                closing = ""
            continue
        if not stripped or _A_COMMENT_LINE.match(line):
            continue
        opener = next((q for q in ('"""', "\'\'\'") if stripped.startswith(q)), "")
        if opener:
            if stripped.count(opener) < 2:
                closing = opener
            continue
        lines.append(stripped)
    return lines


#: Folders the setup's own code is never looked for in: the language table's shared set, its build folders, and the
#: folders a toolchain fills by convention (`app.stacks.languages`).
_NOT_WALKED = NOT_THE_PRODUCT | BUILT_BY_NAME | {"vendor", "bin", "obj"}

#: A configuration file named for what it configures: `gunicorn.conf.py`, `karma.conf.js`, `app.config.ts`.
_A_CONFIGURATION_NAME = re.compile(r"\.(?:config|conf)\.[^./]+$", re.I)


def _what_the_runners_run(setup: Any) -> str:
    """Every word of the declared commands and of the manifest scripts the test commands run, as one text."""
    def get(key: str) -> Any:
        return setup.get(key) if isinstance(setup, dict) else getattr(setup, key, None)

    words = [_command_words(get(key)) for key in ("install", "build", "unit_test", "acceptance_test")]
    words += [str(text) for text in dict(get("kept_scripts") or {}).values()]
    for command in (get("unit_test"), get("acceptance_test")):
        argv = [str(part) for part in command or ()]
        # `python -m package.runner` runs `package/runner.py`.
        words += [argv[i + 1].replace(".", "/") + ".py" for i, part in enumerate(argv[:-1]) if part == "-m"]
    return " ".join(words)


def the_product_s_own_code(names: Any, setup: Any) -> list[str]:
    """Of a proven setup's kept `names`, those that are the product's own source code, not its test setup (LF.2139).

    Kept files are the runner configuration the two test commands depend on, and every later stage is refused a change
    to them. Measured on a service no pack covers: its setup declared its entry and its one-route server stub kept
    beside the runner configuration, and every builder and fixer of the sprint was refused the product's own entry as
    "test configuration" - 17 acceptance tests answered 404 for an hour and a half and the run was cancelled.

    A kept file is the product's own code when it holds behaviour (a code file - not a manifest, a shell start script,
    a document), the harness's one answer for a path calls it the application (`app.analysis.file_kinds`: not a test,
    not a runner's or a tool's configuration), it is not a configuration file by its name, it sits in neither declared
    test directory (a test helper there is the runners'), its name does not say it is about tests, neither test
    command nor the manifest scripts they run name it, and the pack the setup was layered on does not keep it. A kept
    file of that pack which the layer leaves the stage to write (a framework's start script) is the product's too: the
    stage wrote it before the product existed, and the sprints must be able to change it.
    """
    from fnmatch import fnmatch

    from app.analysis.file_kinds import BEHAVIOUR_SUFFIXES, classify_file

    def get(key: str) -> Any:
        return setup.get(key) if isinstance(setup, dict) else getattr(setup, key, None)

    unit_dir, unit_pattern = str(get("unit_dir") or ""), str(get("unit_pattern") or "")
    acceptance_dir = str(get("acceptance_dir") or "")
    run = _what_the_runners_run(setup)
    layered: tuple[str, ...] = ()
    handed: tuple[str, ...] = ()
    if get("layer"):
        from app.stacks import pack_named

        layer = pack_named(str(get("layer")))
        kept_by_it = tuple(layer.kept_files if layer else ())
        # What the layer leaves the stage to write is the stage's, the pack's own kept list or not (LF.2282).
        left_to_the_stage = tuple(layer.framework_files if layer else ())
        layered = tuple(re.sub(r"\{[^}]*\}", "*", path) for path in kept_by_it if path not in left_to_the_stage)
        handed = tuple(re.sub(r"\{[^}]*\}", "*", path) for path in kept_by_it if path in left_to_the_stage)
    found = []
    for name in names or ():
        path = str(name).replace("\\", "/").removeprefix("./")
        file_name = path.rsplit("/", 1)[-1]
        if any(fnmatch(path, pattern) for pattern in handed):
            found.append(path)
            continue
        a_test_of_its_runner = (_within(path, unit_dir) and (unit_dir.strip("/") != BESIDE_THE_CODE
                                                             or fnmatch(file_name, unit_pattern)))
        if (PurePosixPath(path).suffix.lower() not in BEHAVIOUR_SUFFIXES or classify_file(path) != "application"
                or _A_CONFIGURATION_NAME.search(file_name) or file_name.startswith(".")
                or a_test_of_its_runner or _within(path, acceptance_dir) or "test" in file_name.lower()
                or re.search(rf"(?<![\w/.-])(?:\./)?{re.escape(path)}(?![\w/-])", run)
                or any(fnmatch(path, pattern) for pattern in layered)):
            continue
        found.append(path)
    return found


def the_runner_files(setup: dict[str, Any]) -> dict[str, str]:
    """A proven setup's kept files, as recorded, without the product's own code (`the_product_s_own_code`)."""
    kept = dict(setup.get("kept") or {})
    for name in the_product_s_own_code(kept, setup):
        kept.pop(name, None)
    return kept


def _proven_code_with_what_was_kept(setup: dict[str, Any]) -> dict[str, str]:
    """The setup's proven code, with the product code a setup recorded as kept added as the setup's own (LF.2139)."""
    proven = dict(setup.get("proven_code") or {})
    kept = dict(setup.get("kept") or {})
    for name in the_product_s_own_code(kept, setup):
        if len(proven) < 2 and MIN_PROVEN_CODE_LINES <= len(_code_of(str(kept[name]))) <= PROVEN_CODE_LINES:
            proven.setdefault(name, str(kept[name]))
    return proven


def _the_setup_s_own_code(project_root: Path, declared: Declaration) -> dict[str, str]:
    """The product code the setup wrote and leaves in place - neither kept nor a smoke test nor a test - as proven.

    Measured on a stack no pack covers: the specification, written before the setup, created the application with the
    framework's other server interface; the builders followed it, and the product the setup had proven to start no
    longer started. What the setup's own entry did is the one fact proven to run.
    """
    skipped = {*declared.kept_files, *declared.smoke_files}
    tests = tuple(f"{folder.strip('/')}/" for folder in (declared.unit_dir, declared.acceptance_dir) if folder.strip("/"))
    found: dict[str, str] = {}
    try:
        candidates = []
        for folder, folders, files in os.walk(project_root):
            depth = len(Path(folder).relative_to(project_root).parts)
            folders[:] = sorted(name for name in folders
                                if depth < 3 and not name.startswith(".") and name not in _NOT_WALKED)
            candidates.extend(Path(folder) / name for name in files)
        for path in sorted(candidates):
            relative = path.relative_to(project_root).as_posix()
            if (not relative.endswith(_PROVEN_CODE_SUFFIXES) or relative in skipped or relative.startswith(tests)
                    or "test" in relative.rsplit("/", 1)[-1].lower() or relative.rsplit("/", 1)[-1].startswith(".")):
                continue
            if relative.rsplit("/", 1)[-1].startswith(_SCRATCH):
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            code = _code_of(text)
            # A file of a docstring or comments alone says nothing of how the application is made (measured: a
            # package's one-line `__init__.py` and a harness scratch file were recorded, the entry was not).
            if MIN_PROVEN_CODE_LINES <= len(code) <= PROVEN_CODE_LINES:
                found[relative] = text
            if len(found) == 2:
                break
    except OSError:
        logger.debug("Could not read the setup's own code", exc_info=True)
    return found


def _tests_beyond_the_smoke_tests(project_root: Path, parsed: Any, smoke_files: tuple[str, ...]) -> list[str]:
    """The test files whose failing tests are not the setup's smoke tests, when every smoke test passed; [] else."""
    def file_of(test: Any) -> str:
        if test.file:
            return str(test.file).replace("\\", "/").lstrip("./")
        module = str(test.suite or "")
        for smoke in smoke_files:
            if module == smoke.rsplit(".", 1)[0].replace("/", ".") or module.startswith(
                    smoke.rsplit(".", 1)[0].replace("/", ".") + "."):
                return smoke
        parts = module.split(".")
        for cut in range(len(parts), 0, -1):
            for suffix in _PROVEN_CODE_SUFFIXES:
                candidate = "/".join(parts[:cut]) + suffix
                if (project_root / candidate).is_file():
                    return candidate
        return ""

    smoke = set(smoke_files)
    mine = [t for t in parsed.tests if file_of(t) in smoke]
    if not mine or any(t.outcome == "failed" for t in mine):
        return []
    others = sorted({file_of(t) for t in parsed.tests if t.outcome == "failed" and file_of(t) not in smoke})
    if not others or "" in others:
        return []
    return others


_A_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def _without_the_framework(text: str, frameworks: tuple[str, ...]) -> str:
    """`text` with each sentence that names one of `frameworks` left out, its line breaks kept."""
    words = [re.compile(rf"(?<![A-Za-z]){re.escape(name)}(?![A-Za-z])", re.I) for name in frameworks if name]
    lines = []
    for line in str(text or "").splitlines():
        kept = [sentence for sentence in _A_SENTENCE_END.split(line) if not any(word.search(sentence) for word in words)]
        if kept or not line.strip():
            lines.append(" ".join(kept))
    return "\n".join(lines).strip()


def _how_its_kind_is_used(kind: str, language: str) -> tuple[str, ...]:
    """How a pack of this kind and language uses a product with nothing to start (`StackPack.how_it_is_used`); ().

    A proven setup had none, so a green locked suite was the last word on a library: measured on one run, the suite
    put the workspace root on `sys.path` and passed 25 of 25 while `import textkit` from the project folder found
    nothing, and the release probe was the first to say so.
    """
    from app.stacks.packs import ALL_PACKS

    return next((tuple(pack.how_it_is_used) for pack in ALL_PACKS
                 if pack.kind == kind and pack.language == language and pack.how_it_is_used), ())


def _as_it_exists(setup: dict[str, Any], pack: StackPack) -> StackPack:
    """`pack` without what its runners' own layout says about the code, when the setup is a product's that existed before
    the run (`app.stacks.existing_project`): where its entry is and how its modules are reached are the product's."""
    if not setup.get("existing"):
        return pack
    import dataclasses

    return dataclasses.replace(
        pack, title=f"the existing {setup.get('language') or ''} product, as it is".replace("  ", " "), entrypoint="",
        stack=dict(setup.get("stack") or {}), entrypoints=(), wired_by_imports=False, framework_files={}, required_exports={}, required_signatures={},
        design_facts=(), proven_code={}, golden_example={}, release_files={}, guide=str(setup.get("guide") or ""),
        acceptance_guide=str(setup.get("acceptance_guide") or "") or pack.acceptance_guide,
    )


def pack_from(record: dict[str, Any]) -> StackPack | None:
    """The pack a proven setup's contract describes, or None if it is not one."""
    setup = record.get("setup")
    if record.get("pack") != PROVEN_SETUP or not isinstance(setup, dict):
        return None
    try:
        kind = str(setup["kind"])
        stack = dict(setup.get("stack") or {})
        layer = _a_layer_named(setup.get("layer"))
        if layer:
            # Proven on a pack's runner layer: that pack, with this setup's commands, paths and kept files and none of
            # its framework (SF.1). It keeps the pack's test-bug patterns, known errors, entrypoint and release files.
            import dataclasses

            from app.stacks import pack_named

            base = pack_named(layer)
            return _as_it_exists(setup, dataclasses.replace(
                base,
                name=PROVEN_SETUP,
                title=f"Proven setup for {setup.get('stack_line') or 'this stack'} on the {base.title} runners",
                frameworks=(),
                files=the_runner_files(setup),
                install=tuple(tuple(argv) for argv in setup.get("install") or []),
                unit_test=tuple(setup["unit_test"]),
                acceptance_test=tuple(setup["acceptance_test"]),
                unit_report=str(setup["unit_report"]),
                acceptance_report=str(setup["acceptance_report"]),
                unit_dir=str(setup["unit_dir"]),
                acceptance_dir=str(setup["acceptance_dir"]),
                acceptance_pattern=str(setup["acceptance_pattern"]),
                unit_pattern=str(setup["unit_pattern"]),
                kept_files=tuple(the_runner_files(setup)),
                kept_scripts=dict(setup.get("kept_scripts") or {}),
                smoke_files={},
                stack={**dict(base.stack), **stack},
                framework_files={},
                proven_code=_proven_code_with_what_was_kept(setup),
                # The pack's guide is written for its own framework: measured, a Falcon product's builders were told
                # to test routes through FastAPI's test client, and the setup's own guide was dropped. The setup's
                # guide first, then the pack's with every sentence naming its framework left out.
                guide="\n".join(part for part in (str(setup.get("guide") or "").strip(),
                                                   _without_the_framework(base.guide, base.frameworks)) if part),
                acceptance_guide=_without_the_framework(base.acceptance_guide, base.frameworks)
                or str(setup.get("acceptance_guide") or ""),
                # A release file that names the pack's own framework (its server command) fits no other framework:
                # measured, the Python pack's Dockerfile runs `uvicorn ...` for a Falcon product. Better none.
                release_files={path: text for path, text in base.release_files.items()
                               if not any(word in text.lower() for word in base.frameworks)},
            ))
        return _as_it_exists(setup, StackPack(
            name=PROVEN_SETUP,
            title=f"Proven setup for {setup.get('stack_line') or 'this stack'}",
            kind=kind,
            language=str(setup.get("language") or ""),
            frameworks=(),
            # A contract or library entry written before LF.2139 may list the product's own code as kept: read without.
            files=the_runner_files(setup),
            install=tuple(tuple(argv) for argv in setup.get("install") or []),
            unit_test=tuple(setup["unit_test"]),
            acceptance_test=tuple(setup["acceptance_test"]),
            unit_report=str(setup["unit_report"]),
            acceptance_report=str(setup["acceptance_report"]),
            unit_dir=str(setup["unit_dir"]),
            acceptance_dir=str(setup["acceptance_dir"]),
            acceptance_pattern=str(setup["acceptance_pattern"]),
            unit_pattern=str(setup["unit_pattern"]),
            kept_files=tuple(the_runner_files(setup)),
            kept_scripts=dict(setup.get("kept_scripts") or {}),
            smoke_files={},
            guide=str(setup.get("guide") or ""),
            acceptance_guide=str(setup.get("acceptance_guide") or "")
            or f"An acceptance test meets the product the way its user does: {_MEETS.get(kind, '')}.",
            stack=stack,
            production_build=tuple(setup.get("build") or ()),
            proven_code=_proven_code_with_what_was_kept(setup),
            how_it_is_used=_how_its_kind_is_used(kind, str(setup.get("language") or "")),
        ))
    except (KeyError, TypeError):
        logger.debug("Unreadable proven setup in the contract", exc_info=True)
        return None


def prove(
    repo_root: str | Path,
    project: str,
    stack: Any,
    *,
    brief: str = "",
    title: str = "",
    run: Runner | None = None,
    keep: bool = True,
) -> ScaffoldResult:
    """Prove the declared setup the way a pack's scaffold is proven, and record it if it passes.

    `keep=False` proves it and stops there - no contract, commit or library entry is written: how the nightly check
    replays each library entry on an empty project (scaffolding plan SF.0b).
    """
    root = Path(repo_root)
    project_root = root / project
    result = ScaffoldResult(ok=False, pack=PROVEN_SETUP, project=project)
    declared, problem = read_declaration(project_root, product_kind(stack, brief))
    if declared is None:
        result.problem = problem
        return result
    result.level = "declaration"
    from app.stacks import the_project_folder_as_its_package

    marker = the_project_folder_as_its_package(project_root, stack)
    if marker:
        result.problem = (
            f"`{project}/{marker}` makes the project folder itself the package, so only an install of this project "
            "imports it: a program that copies the project, or puts its folder on its path, finds no package. Move the "
            f"package's files into a folder of its own inside the project (`{project}/<package>/`, or "
            f"`{project}/src/<package>/`), and point the manifest at that folder."
        )
        return result
    run = run or sandbox_runner(root)
    # A known-broken dependency release held back before the setup's own install, as at a pack's scaffold (LF.2076).
    from app.stacks import held_back

    held_back.apply(project_root, declared.install)

    for argv in declared.install:
        code = _step(result.steps, argv, run(list(argv), "install", project))
        if code != 0:
            code = _step(result.steps, argv, run(list(argv), "install", project))
        if code != 0:
            result.problem = f"`{' '.join(argv)}` failed in {project}/: {where_it_failed(result.steps[-1]['output'], 1200)}"
            return result
    result.level = "install"

    # The build too: a smoke test can pass without compiling anything, and
    # the configuration the build reads is then kept unproven. One run's kept
    # `tsconfig.json` had `lib` as a string where the compiler wants a list,
    # and the product could not be built from then on.
    if declared.build:
        code = _step(result.steps, declared.build, run(list(declared.build), "build", project))
        if code != 0:
            result.problem = (
                f"`{' '.join(declared.build)}` failed in {project}/: {where_it_failed(result.steps[-1]['output'], 1200)}"
            )
            return result
        result.level = "build"

    for label, argv, report in (
        ("unit", declared.unit_test, declared.unit_report),
        ("acceptance", declared.acceptance_test, declared.acceptance_report),
    ):
        for _attempt in range(2):
            junit.clear(project_root / report)
            code = _step(result.steps, argv, run(list(argv), "test", project))
            parsed = junit.read(project_root / report)
            if code == 0 and parsed.found and parsed.passed >= 1 and not parsed.failed:
                break
            beyond = _tests_beyond_the_smoke_tests(project_root, parsed, declared.smoke_files)
            if beyond:
                # Measured on a setup stage: it wrote the product's acceptance tests beside its smoke test, the proof
                # ran them all on a product not yet written, and two attempts were "not proven" on 15 and 10 tests
                # that were never the setup's. The suite's writers write those, after the setup; these go, and the
                # runners are asked again.
                for relative in beyond:
                    (project_root / relative).unlink(missing_ok=True)
                result.steps.append({"command": "remove " + ", ".join(beyond), "exit_code": 0,
                                     "output": "test files beyond the smoke tests: the suite's writers write those"})
                junit.clear(project_root / report)
                code = _step(result.steps, argv, run(list(argv), "test", project))
                parsed = junit.read(project_root / report)
                if code == 0 and parsed.found and parsed.passed >= 1 and not parsed.failed:
                    break
        else:
            result.problem = (
                f"The {label} smoke test did not pass through `{' '.join(argv)}` "
                f"(exit {code}, {parsed.passed} passed, {parsed.failed} failed, report "
                f"`{report}` {'found' if parsed.found else 'missing'}). Its output ended:\n"
                f"{result.steps[-1]['output'][-1200:]}"
            )
            return result
        result.level = label

    # A runner that passes a passing smoke test proves nothing about failures (LF.1594): measured, a setup's own
    # JUnit wrapper crashed on the first failing test, and the suite never wrote a report. Each runner is run with a
    # failing and a raising test added, and its report must name both as failed.
    from app.stacks import runner_check

    for label, argv, report, folder, pattern in (
        ("unit", declared.unit_test, declared.unit_report, declared.unit_dir, declared.unit_pattern),
        ("acceptance", declared.acceptance_test, declared.acceptance_report, declared.acceptance_dir,
         declared.acceptance_pattern),
    ):
        checked = runner_check.reports_failures(project_root, argv, report, folder, pattern, run, project, label)
        result.steps.append(checked.step)
        if not checked.ok:
            result.problem = checked.problem
            return result

    if not keep:
        result.ok = True
        return result
    kept = {name: (project_root / name).read_text(encoding="utf-8", errors="replace") for name in declared.kept_files}
    # What a later run on the same stack replays instead of asking an agent
    # (`replay`): the declaration and every file it names, as proven.
    replayable = {
        "declaration": (project_root / DECLARATION_FILE).read_text(encoding="utf-8", errors="replace"),
        "files": {
            name: (project_root / name).read_text(encoding="utf-8", errors="replace")
            # Never the product's own code, kept or not: another product replaying it would start from this one's.
            for name in (*declared.kept_files, *declared.smoke_files, *_the_layer_s_framework_files(declared, project))
            if (project_root / name).is_file()
        },
    }
    proven_code = _the_setup_s_own_code(project_root, declared)
    for relative in declared.smoke_files:
        (project_root / relative).unlink(missing_ok=True)
    for report in (declared.unit_report, declared.acceptance_report):
        junit.clear(project_root / report)
    (project_root / DECLARATION_FILE).unlink(missing_ok=True)

    setup = {
        "kind": declared.kind,
        "language": _the_language(stack),
        "stack_line": _stack_line(stack),
        "stack": {
            key: str(getattr(stack, key, "") or "")
            for key in ("language", "framework", "frontend_framework", "testing_framework")
            if getattr(stack, key, "")
        },
        "install": [list(argv) for argv in declared.install],
        "build": list(declared.build),
        "unit_test": list(declared.unit_test),
        "acceptance_test": list(declared.acceptance_test),
        "unit_report": declared.unit_report,
        "acceptance_report": declared.acceptance_report,
        "unit_dir": declared.unit_dir,
        "acceptance_dir": declared.acceptance_dir,
        "unit_pattern": declared.unit_pattern,
        "acceptance_pattern": declared.acceptance_pattern,
        "kept": kept,
        "kept_scripts": _scripts_the_commands_run(project_root, [declared.unit_test, declared.acceptance_test]),
        "guide": declared.guide,
        "acceptance_guide": declared.acceptance_guide,
        "layer": declared.layer,
        "proven_code": proven_code,
        # The acceptance smoke test that passed: the shape QA's tests copy
        # (`app.acceptance.requests`), kept though the file itself is removed.
        "acceptance_example": next(
            (text for name, text in replayable["files"].items()
             if name in declared.smoke_files and name.startswith(f"{declared.acceptance_dir}/")),
            "",
        ),
    }
    pack = pack_from({"pack": PROVEN_SETUP, "setup": setup})
    if pack is None:
        result.problem = "The proven setup could not be recorded."
        return result
    # The package the brief names, as a pack's scaffold records it: the one its user imports, whatever the folder is.
    from app.stacks import the_python_package

    package = the_python_package(project, brief) if setup["language"] == "python" else None
    # The run's own kind beside the setup's: a setup replayed from a run of another kind declares that run's kind, and
    # a library or command whose setup declared a service was started as one at every green suite run.
    run_kind = product_kind(stack, brief)
    contract.write(root, pack, project, title or project, package,
                   extra={"setup": setup, **({"product_kind": run_kind} if run_kind else {})})
    result.level = "recorded"
    try:
        from app.tools.version_control import commit_all

        commit_all(root, f"Scaffold: {pack.title}")
    except Exception:  # noqa: BLE001 - history is a convenience, not the setup
        logger.debug("Could not commit the proven setup", exc_info=True)
    # Of the product's code the smoke tests import, only a package marker that defines nothing (an empty
    # `__init__.py`) goes with the entry. Measured: a library's setup carried its package with the product's own
    # functions stubbed, and every later library on the stack was replayed with that package, its interface and its
    # guide; anything that defines something is the product's, and the entry is not kept.
    from app.analysis.package_markers import defines_nothing_of_its_own

    for name in _smoke_tests_import_the_product(project_root, declared, replayable["files"]):
        if defines_nothing_of_its_own(name, project_root):
            replayable["files"][name] = (project_root / name).read_text(encoding="utf-8", errors="replace")
    beyond = _smoke_tests_import_the_product(project_root, declared, replayable["files"])
    if beyond:
        logger.warning("The proven setup is not kept for later runs: its smoke tests import %s, the product's own "
                       "code, which a later project does not have", ", ".join(beyond[:3]))
    else:
        remember(stack, replayable, project=project, brief=brief)
    result.ok = True
    return result


# --- the library of proven setups ----------------------------------------------
#
# Measured on one run: the setup stage took 37 minutes and was not proven
# twice, and the run went on without a proven setup - for a stack an earlier
# run had already set up and proven. A setup that passes is kept, keyed by its
# stack, and a later run on the same stack replays it and proves it again
# before any agent is asked.


def library_directory() -> Path:
    return Path(os.environ.get("PROVEN_SETUP_LIBRARY") or "/app/data/proven-setups")


def library_key(stack: Any) -> str:
    """The exact wording of the stack, as a file name. Kept so an entry written before `canonical_key` is found."""
    return re.sub(r"[^a-z0-9]+", "-", _stack_line(stack).lower()).strip("-")[:120] or "stack"


#: What a stack is made of, by the names the stack selector uses for them. A table, not a rule: a name missing
#: here falls back to the first word the selector wrote, and the entry is then found only by that word.
_LANGUAGES = (
    ("typescript", ("typescript",)), ("javascript", ("javascript", "node.js", "nodejs")), ("python", ("python",)),
    ("ruby", ("ruby",)), ("go", ("golang", "go")), ("rust", ("rust",)), ("java", ("java",)), ("kotlin", ("kotlin",)),
    ("php", ("php",)), ("csharp", ("c#", "csharp", ".net")),
)
_FRAMEWORKS = (
    ("hono", ("hono",)), ("express", ("express",)), ("fastify", ("fastify",)), ("koa", ("koa",)),
    ("nest", ("nestjs", "nest.js")), ("fastapi", ("fastapi",)), ("flask", ("flask",)), ("django", ("django",)),
    ("stdlib", ("standard library", "standard-library", "stdlib", "http.server", "net/http")),
    ("sinatra", ("sinatra",)), ("rails", ("rails",)), ("gin", ("gin",)), ("spring", ("spring",)),
    ("axum", ("axum",)), ("actix", ("actix",)), ("laravel", ("laravel",)),
)
_UNIT_RUNNERS = (
    ("vitest", ("vitest",)), ("jest", ("jest",)), ("mocha", ("mocha",)),
    ("nodetest", ("node:test", "node --test", "node test runner", "node's test runner")),
    ("pytest", ("pytest",)), ("unittest", ("unittest",)), ("rspec", ("rspec",)), ("minitest", ("minitest",)),
    ("gotest", ("go test", "testing package")), ("phpunit", ("phpunit",)), ("junit", ("junit",)),
)
#: An acceptance runner is not the unit runner: named only when nothing else is.
_ONLY_ACCEPTANCE = ("playwright",)


def _first_of(table: tuple, text: str) -> str:
    """The canonical name whose alias appears earliest in `text`; "" when none does."""
    best, at = "", len(text) + 1
    for name, aliases in table:
        for alias in aliases:
            found = re.search(rf"(?<![a-z0-9]){re.escape(alias)}(?![a-z0-9])", text)
            if found and found.start() < at:
                best, at = name, found.start()
    return best


def canonical_key_of(text: str) -> str:
    """`language|framework|unit runner` of a stack described in words, or "" when its language is not known."""
    lowered = str(text or "").lower().replace("-", " ").replace("_", " ")
    language = _first_of(_LANGUAGES, lowered)
    if not language:
        return ""
    framework = _first_of(_FRAMEWORKS, lowered) or _word_after("framework", lowered) or "none"
    runner = _first_of(_UNIT_RUNNERS, lowered) or ("playwright" if "playwright" in lowered else "none")
    return f"{language}|{framework}|{runner}"


def _word_after(label: str, text: str) -> str:
    """The word that follows `label` in a file name or a sentence - how a framework outside the table is named."""
    found = re.search(rf"(?<![a-z0-9]){label}[ :]+([a-z0-9][a-z0-9.]*)", text)
    return found.group(1).strip(".") if found else ""


def canonical_key(stack: Any) -> str:
    framework = str(getattr(stack, "framework", "") or "")
    parts = [str(getattr(stack, "language", "") or ""), f"framework {framework}", str(getattr(stack, "testing_framework", "") or "")]
    return canonical_key_of(" ".join(parts))


def _kind_of_entry(path: Path) -> str:
    """The product kind a library entry was proven for (its declaration's `kind`), or "" when it cannot be read."""
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
        declared = json.loads(record["declaration"]) if isinstance(record.get("declaration"), str) else {}
        return str(declared.get("kind") or "").strip().lower().replace("-", "_")
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return ""


def _kept_with_placeholders(path: Path) -> bool:
    """Whether a library entry was kept with its product's names as placeholders (`ENTRY_FORMAT`)."""
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("format") == ENTRY_FORMAT
    except (OSError, ValueError, AttributeError):
        return False


def _of_this_kind(paths: Sequence[Path], kind: str) -> list[Path]:
    """The entries proven for the same kind of product as `kind`; none when the kind is not known, and none kept
    before the product's names were placeholders (`ENTRY_FORMAT`): those hold another product's names and code.

    A setup carries the code its smoke tests need: a service entry replayed into a library put a stub web server, a
    package named for another product and a start line that runs it into the library (measured: the library's start
    line failed for a stranger and its mutation probe changed the stub, not the library). An unknown kind matched every
    entry, so a run whose kind was misread found the service entry again (LF.2150): nothing is replayed without one.
    """
    wanted = str(kind or "").strip().lower().replace("-", "_")
    return [path for path in paths if wanted and _kind_of_entry(path) == wanted and _kept_with_placeholders(path)]


#: First words of a stack's framework that name no package: the runtime itself, or that there is none.
_NO_FRAMEWORK = frozenset({"", "none", "no", "stdlib", "plain", "pure", "vanilla", "native", "built", "standard",
                           "browser", "custom", "a", "the"})


def uses_its_framework(entry: dict[str, Any], stack: Any) -> bool:
    """Whether a library entry that holds an application uses the stack's framework, in code or a manifest; True when
    the stack has none, and for an entry of runner configuration alone, which serves nothing.

    Measured (M2.24): a setup of a service on its language's own HTTP server was picked for a stack with a framework,
    proved - it starts and answers - and was kept again under that framework's name. 16 entries of the library held the
    stub of one product so, and every later service on the framework started from it: none of 21 locked tests passed in
    three rounds of one run, whose report advised deleting the real application. Comments do not count: the stub's own
    say which framework it does without.
    """
    from app.stacks.framework_names import core

    files = entry.get("files")
    try:
        declaration = json.loads(entry["declaration"])
    except (KeyError, TypeError, ValueError):
        return False
    if not isinstance(files, dict) or not isinstance(declaration, dict):
        return False
    smoke = set(declaration.get("smoke_files") or ())
    if not the_product_s_own_code([name for name in files if name not in smoke], declaration):
        return True
    wanted = core(str(getattr(stack, "framework", "") or ""))
    first = re.split(r"[^a-z0-9.#+]+", wanted)[0]
    known = _first_of(_FRAMEWORKS, wanted)
    if known == "stdlib" or (not known and (first in _NO_FRAMEWORK or first == _first_of(_LANGUAGES, wanted)
                                            or _first_of(_LANGUAGES, first))):
        return True
    names = dict(_FRAMEWORKS).get(known, ()) or (first,)
    text = "\n".join("\n".join(_code_of(str(content))) for content in files.values()).lower()
    return any(name in text for name in names)


def _for_this_framework(paths: Sequence[Path], stack: Any) -> list[Path]:
    """The library entries whose files use the stack's framework (`uses_its_framework`)."""
    kept = []
    for path in paths:
        try:
            entry = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(entry, dict) and uses_its_framework(entry, stack):
            kept.append(path)
    return kept


def _entry_for(stack: Any, kind: str = "") -> Path | None:
    """The library file for this stack: its exact wording, else the newest entry of the same language, framework and runner.

    With `kind`, only an entry proven for that kind of product.
    """
    directory = library_directory()
    exact = directory / f"{library_key(stack)}.json"
    if exact.is_file() and _for_this_framework(_of_this_kind([exact], kind), stack):
        return exact
    wanted = canonical_key(stack)
    if not wanted or not directory.is_dir():
        return None
    entries = [(path, canonical_key_of(path.stem)) for path in directory.glob("*.json")]
    matches = _for_this_framework(_of_this_kind([path for path, key in entries if key == wanted], kind), stack)
    if not matches:
        # An old entry's file name was cut at 120 characters, often before its runner: language and framework alone
        # then decide, and the proof the caller runs rejects a wrong runner.
        language, framework, _runner = wanted.split("|")
        matches = _for_this_framework(
            _of_this_kind([path for path, key in entries if key == f"{language}|{framework}|none"], kind), stack)
    return max(matches, key=lambda path: path.stat().st_mtime, default=None)


_IMPORTED = re.compile(r"^\s*(?:from\s+([A-Za-z_][\w.]*)\s+import|import\s+([A-Za-z_][\w.]*))|"
                       r"(?:require\(|from\s+)['\"](\.{1,2}/[^'\"]+)['\"]", re.M)


def _smoke_tests_import_the_product(project_root: Path, declared: Declaration, files: dict[str, str]) -> list[str]:
    """The product modules a proven setup's smoke tests import - neither kept nor smoke files - or [] (SF.0b, SP.2a).

    A smoke test that imports the product's own module passes in the run that wrote both, and fails in every later
    run the entry is replayed into: the module is not there. Read for Python imports and relative JavaScript ones.
    """
    replayed = {Path(name).as_posix() for name in files}
    found = []
    for smoke in declared.smoke_files:
        text = str(files.get(smoke) or "")
        for python_name, _, relative in (m.groups() for m in _IMPORTED.finditer(text)):
            name = python_name or _
            if relative:
                target = os.path.normpath((Path(smoke).parent / relative).as_posix()).replace("\\", "/")
                candidates = [target + suffix for suffix in ("", ".js", ".ts", ".mjs", "/index.js", "/index.ts")]
            elif name:
                top = name.split(".")[0]
                candidates = [f"{top}.py", f"{top}/__init__.py"] if (project_root / top).exists() or (
                    project_root / f"{top}.py").exists() else []
            else:
                continue
            existing = [c for c in candidates if (project_root / c).is_file()]
            if existing and not any(c in replayed for c in candidates):
                found.append(existing[0])
    return sorted(set(found))


#: What a library entry written with its product's names as placeholders says it is (`remember`). An entry without it
#: was kept with the names, code and guides of the product that proved it - measured: one library's package, smoke tests
#: and guide replayed into the next library on the stack - and is never replayed.
ENTRY_FORMAT = "names-as-placeholders"
#: The shortest name taken for a product's own: shorter ones are words of the setup's own.
_SHORTEST_NAME = 3


def the_product_s_names(project: str, brief: str = "") -> dict[str, str]:
    """A product's own names, each with the placeholder a library entry keeps in its place.

    The project folder is `{{project}}`; the package every pack fills as `{{package}}` - the one the brief names, else
    the folder's name made an identifier - and the folder's identifier form are `{{package}}`, which wins where the
    names are the same.
    """
    from app.stacks import python_package_name, stated_module

    names: dict[str, str] = {}
    for name, placeholder in ((stated_module(brief) or "", "{{package}}"),
                              (python_package_name(project) if project else "", "{{package}}"),
                              (project, "{{project}}")):
        if len(name) >= _SHORTEST_NAME:
            names.setdefault(name, placeholder)
    return names


def _with_placeholders(text: str, names: dict[str, str]) -> str:
    """`text` with each of the product's names, as a whole word, replaced by its placeholder; the longest first."""
    for name in sorted(names, key=len, reverse=True):
        text = re.sub(rf"(?<![\w-]){re.escape(name)}(?![\w-])", names[name], text)
    return text


def _with_names(text: str, project: str, brief: str = "") -> str:
    """`text` with the placeholders filled with this project's names: the values every pack's files are filled with."""
    from app.stacks import python_package_name, stated_module

    values = {"project": project, "package": stated_module(brief) or python_package_name(project)}
    return re.sub(r"\{\{(project|package)\}\}", lambda found: values[found.group(1)], text)


#: A brief's code quote that is a call - `name(argument)`, `package.name(argument)` - names the product's interface. Only
#: a quote that starts with the call: in `limit - len(suffix)` the call is the language's own.
_A_QUOTED_SPAN = re.compile(r"`([^`\n]+)`")
_A_CALL = re.compile(r"^\s*(?:[A-Za-z_][A-Za-z0-9_]*\.)*([A-Za-z_][A-Za-z0-9_]*)\s*\(")


def _the_brief_s_own_calls(brief: str) -> set[str]:
    """The functions a brief names in code quotes (`name(argument)`): the interface of the product it is for."""
    return {found.group(1) for span in _A_QUOTED_SPAN.findall(brief or "") if (found := _A_CALL.match(span))
            and len(found.group(1)) >= _SHORTEST_NAME}


def _names_any(text: Any, words: set[str]) -> list[str]:
    return sorted(word for word in words if re.search(rf"(?<![\w-]){re.escape(word)}(?![\w-])", str(text or "")))


def library_entry(replayable: dict[str, Any], project: str = "", brief: str = "") -> dict[str, Any] | None:
    """What the library keeps of a proven setup: its files and declaration with the product's names as placeholders;
    None when it is the product's own and is not kept.

    Measured: entries were kept as written, so a library replayed another library's package name, its manifest, its
    smoke tests importing that product's functions and a guide naming them - one replay did not prove and was set aside,
    and others proved and shipped the other product's package inside the new one. A guide naming a function of the
    brief that proved it is left out (the entry is kept without it); a file naming one is the product's, and the entry
    is not kept.
    """
    names = the_product_s_names(project, brief)
    own_calls = _the_brief_s_own_calls(brief) - set(names)
    try:
        declaration = json.loads(str(replayable["declaration"]))
        files = dict(replayable.get("files") or {})
    except (KeyError, TypeError, ValueError):
        return None
    if not isinstance(declaration, dict):
        return None
    for guide in ("guide", "acceptance_guide"):
        if _names_any(declaration.get(guide), own_calls):
            declaration[guide] = ""
    named = sorted({word for text in files.values() for word in _names_any(text, own_calls)})
    if named:
        logger.warning("The proven setup is not kept for later runs: its files name %s, the product's own interface",
                       ", ".join(named[:3]))
        return None
    return {
        "format": ENTRY_FORMAT,
        "declaration": _with_placeholders(json.dumps(declaration, indent=2) + "\n", names),
        "files": {_with_placeholders(str(name), names): _with_placeholders(str(text), names)
                  for name, text in files.items()},
    }


def remember(stack: Any, replayable: dict[str, Any], project: str = "", brief: str = "") -> None:
    """Keep a proven setup for later runs on the same stack: under the stack's own wording, and findable by what it is.

    Kept as `library_entry` gives it: with `project`'s names as placeholders, and nothing of the product `brief` is for.
    """
    entry = library_entry(replayable, project, brief)
    if entry is None:
        return
    if not uses_its_framework(entry, stack):
        logger.warning("The proven setup is not kept for later runs: its application does not use this stack's framework")
        return
    try:
        directory = library_directory()
        directory.mkdir(parents=True, exist_ok=True)
        (directory / f"{library_key(stack)}.json").write_text(json.dumps(entry), encoding="utf-8")
    except (OSError, TypeError, ValueError):
        logger.debug("Could not keep the proven setup", exc_info=True)


def _command_words(command: Any) -> str:
    """A declared command as words: one argv list, a list of them (a setup may declare several), or a string."""
    if isinstance(command, str):
        return command
    if isinstance(command, (list, tuple)):
        return " ".join(_command_words(part) for part in command)
    return ""


def _chosen_by(model: Any, stack: Any, kind: str = "") -> Path | None:
    """The library entry a model picks as the closest to this stack, or None. Never raises, and asks at most once.

    The names a stack selector uses vary from run to run, and a table of aliases cannot keep up with them; reading
    two lines and saying "that one is close enough" is what a model does easily. A wrong pick costs nothing but the
    proof the caller runs on the replayed files, which no agent is asked to read.
    """
    try:
        entries = _for_this_framework(_of_this_kind(
            sorted(library_directory().glob("*.json"), key=lambda path: path.stat().st_mtime, reverse=True), kind), stack)[:12]
        if not entries or model is None:
            return None
        lines = []
        for number, path in enumerate(entries, 1):
            record = json.loads(path.read_text(encoding="utf-8"))
            declared = json.loads(record.get("declaration") or "{}") if isinstance(record.get("declaration"), str) else {}
            lines.append(
                f"{number}. stack: {path.stem.replace('-', ' ')[:110]}; unit test: {_command_words(declared.get('unit_test'))}; "
                f"files: {', '.join(sorted(record.get('files') or {}))[:120]}"
            )
        from langchain_core.messages import HumanMessage

        from app.agents.thinking import without_reasoning

        asked = (
            "Setups proven in earlier runs, each for a stack:\n" + "\n".join(lines)
            + f"\n\nThis run's stack: {_stack_line(stack)}.\n\nWhich one is close enough to start from: the same "
            "language and framework, and a test runner the project can use as it stands? Reply with its number alone, "
            "or 0 if none is."
        )
        from app.observability.direct_calls import config_for_this_run

        reply = without_reasoning(model).invoke([HumanMessage(content=asked)], **config_for_this_run("stack_setup"))
        from app.models.reply_text import reply_text

        text = reply_text(reply)
        found = re.search(r"\d+", text or "")
        number = int(found.group(0)) if found else 0
        return entries[number - 1] if 1 <= number <= len(entries) else None
    except Exception:  # noqa: BLE001 - nothing is replayed, and the agent sets the project up as before
        logger.debug("Could not ask for a library entry", exc_info=True)
        return None


#: The library entry each project was last given by `replay`, so a replay that does not prove can be set aside.
_REPLAYED: dict[str, Path] = {}


def _the_layer_s_framework_files(declared: Any, project: str) -> list[str]:
    """The framework files a layered setup's stage wrote (its entry, its manifest): kept with the entry (HR2.SS.1)."""
    from app.stacks import pack_named, python_package_name

    layer = pack_named(str(getattr(declared, "layer", "") or "")) if getattr(declared, "layer", "") else None
    if layer is None:
        return []
    package = python_package_name(project)
    # Every file the layer and the stage wrote, not the framework's alone: the layer's own package marker
    # (`<package>/__init__.py`) is what its smoke tests import, and an entry without it was refused as importing
    # the product's code (measured on the first falcon run after LF.732: proven, not kept).
    return list(dict.fromkeys(layer.filled(path, project, project, package)
                              for path in (*layer.framework_files, *layer.files, *layer.smoke_files)))


def _the_layer_first(project_root: Path, declaration: str) -> list[str]:
    """Write the runner layer an entry's declaration names, before the entry's own files; the paths written.

    Harness review HR2.SS.1: a layered entry held its declaration, kept and smoke files only, so a replay lacked the
    layer's manifests and runners and never proved - 0 replays in 106 workspaces.
    """
    from app.stacks import pack_named

    try:
        layer = pack_named(str(json.loads(declaration).get("layer") or ""))
    except (ValueError, AttributeError):
        return []
    if layer is None or not layer.framework_files:
        return []
    before = {p for p in project_root.rglob("*") if p.is_file()}
    write_runner_layer(project_root, layer, project_root.name, project_root.name)
    return sorted(p.relative_to(project_root).as_posix() for p in project_root.rglob("*") if p.is_file() and p not in before)


def replay(project_root: Path, stack: Any, model: Any = None, kind: str = "", brief: str = "") -> list[str]:
    """Write a setup proven in an earlier run for this stack into `project_root`; the paths written, or [].

    A stack the selector worded differently from the run that proved the setup still finds it (same language,
    framework and unit runner): measured, three Python entries and a Hono one sat in the library unused because
    each run's wording differed. The caller proves the replayed files again before any agent is asked, so a
    wrong match is rejected there. The entry's placeholders are filled with this project's names (`library_entry`).
    """
    entry = _entry_for(stack, kind) or _chosen_by(model, stack, kind)
    if entry is None:
        return []
    try:
        record = json.loads(entry.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    files = record.get("files") if isinstance(record, dict) else None
    if not isinstance(files, dict) or not isinstance(record.get("declaration"), str):
        return []
    project = project_root.name
    declaration = _with_names(record["declaration"], project, brief)
    written: list[str] = _the_layer_first(project_root, declaration)
    for name, text in {**files, DECLARATION_FILE: declaration}.items():
        # Already relative to the project (`prove` kept them so): a package folder named like the project is kept.
        relative = _inside(_with_names(str(name), project, brief))
        if relative is None or not isinstance(text, str):
            continue
        text = _with_names(text, project, brief)
        target = project_root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        if relative not in written:
            written.append(relative)
    if written:
        _REPLAYED[str(project_root)] = entry
        # Kept on disk too: a worker restarted between the replay and its proof (a deploy) forgot it, and an entry
        # that no longer proves was never set aside (scaffolding plan SF.0b).
        try:
            marker = _replayed_marker(project_root)
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_text(str(entry), encoding="utf-8")
        except OSError:
            logger.debug("Could not keep which entry was replayed", exc_info=True)
    return written


def _replayed_marker(project_root: Path) -> Path:
    """Where the replayed entry's path is kept: the workspace's harness folder, above the project."""
    return project_root.parent / ".harness" / f"replayed-setup-{project_root.name}"


def set_aside_what_did_not_prove(project_root: Path) -> str:
    """Move the library entry replayed into `project_root` to the library's `failed/` folder; its name, or "".

    A proven setup that no longer proves is replayed again on every run of its stack. Measured on one night: the same
    entry, whose install ran a bare `pip` with no project environment, failed its proof on three runs in a row and cost
    each 15 to 25 minutes before the setup stage was asked. Kept, not deleted: what it was stays readable.
    """
    entry = _REPLAYED.pop(str(project_root), None)
    marker = _replayed_marker(project_root)
    if entry is None:
        try:
            entry = Path(marker.read_text(encoding="utf-8").strip())
        except OSError:
            entry = None
    marker.unlink(missing_ok=True)
    if entry is None or not entry.is_file():
        return ""
    try:
        failed = entry.parent / "failed"
        failed.mkdir(parents=True, exist_ok=True)
        entry.replace(failed / entry.name)
        return entry.name
    except OSError:
        return ""


def check_the_library(scratch: Path, run_for: Any = None) -> list[tuple[str, bool, str]]:
    """Each library entry replayed on an empty project and proven; one that fails is set aside. (name, ok, problem).

    The devcontainer `test.sh` pattern (scaffolding plan SF.0b): an entry that no longer proves - a toolchain or a
    pinned version moved under it - is found at night, not by the next run that replays it and pays its proof first.
    `run_for(project_root)` gives the runner for a project; the sandbox's by default.
    """
    results: list[tuple[str, bool, str]] = []
    for entry in sorted(library_directory().glob("*.json")):
        try:
            record = json.loads(entry.read_text(encoding="utf-8"))
            declaration = json.loads(record["declaration"])
            files = dict(record.get("files") or {})
        except (OSError, ValueError, KeyError, TypeError):
            results.append((entry.name, False, "unreadable"))
            continue
        workspace = scratch / entry.stem[:60]
        shutil.rmtree(workspace, ignore_errors=True)
        project_root = workspace / "product"
        project_root.mkdir(parents=True)
        filled = _with_names(record["declaration"], project_root.name)
        _the_layer_first(project_root, filled)  # as a run's replay does (HR2.SS.1)
        for name, text in {**files, DECLARATION_FILE: filled}.items():
            relative = _inside(_with_names(str(name), project_root.name))
            if relative is not None and isinstance(text, str):
                (project_root / relative).parent.mkdir(parents=True, exist_ok=True)
                (project_root / relative).write_text(_with_names(text, project_root.name), encoding="utf-8")
        stack = SimpleNamespace(product_kind=str(declaration.get("kind") or ""))
        run = run_for(workspace) if run_for else None
        proved = prove(workspace, "product", stack, run=run, keep=False)
        if not proved.ok:
            failed = entry.parent / "failed"
            failed.mkdir(parents=True, exist_ok=True)
            entry.replace(failed / entry.name)
        results.append((entry.name, proved.ok, proved.problem))
        shutil.rmtree(workspace, ignore_errors=True)
    return results


def leave_to_the_agents(project_root: Path) -> None:
    """Remove the declaration of a setup that was never proven; the agents build on the rest."""
    (project_root / DECLARATION_FILE).unlink(missing_ok=True)


__all__ = [
    "ATTEMPTS", "DECLARATION_FILE", "PROVEN_SETUP", "already_set_up", "leave_to_the_agents",
    "build_setup_request", "draft_declaration", "enabled", "library_key", "pack_from", "problems_with", "prove", "read_declaration",
    "noted", "remember", "replay", "canonical_key", "canonical_key_of", "set_aside_what_did_not_prove",
    "ENTRY_FORMAT", "library_entry", "the_product_s_names",
    "write_draft_declaration",
]
