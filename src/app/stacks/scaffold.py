"""Write a pack into the project directory and prove its tests run.

The order is the point: files, install, then the pack's own two smoke tests -
one unit, one acceptance - through exactly the commands the harness will use
for the rest of the run. Only a scaffold whose smoke tests pass is kept as one;
the smoke tests are then removed, because a test that asserts nothing about the
product has no place in it.

A scaffold that cannot be proven (no network for the install, a toolchain the
image lacks) is not a reason to fail the run: the result says why, and the run
continues the way every run did before packs existed.
"""

from __future__ import annotations

import logging
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Sequence

from app.acceptance import junit
from app.stacks import StackPack
from app.stacks import contract

logger = logging.getLogger(__name__)

#: How much of a failing command's output a result keeps: enough that the line
#: naming the error is still in it, ahead of a tool's closing advice.
OUTPUT_TAIL_CHARS = 6_000

#: Runs one argv in a directory of the workspace: (argv, category, working
#: directory relative to the workspace) -> {"returncode", "stdout", "stderr"}
#: or {"error"}. Injected so tests need no toolchain.
Runner = Callable[[Sequence[str], str, str], dict[str, Any]]


@dataclass
class ScaffoldResult:
    ok: bool
    pack: str
    project: str
    steps: list[dict[str, Any]] = field(default_factory=list)
    problem: str = ""
    #: How far a custom setup's proof got: "", declaration, install, build, unit, acceptance, recorded (HR2.SS.4).
    level: str = ""


def entrypoint_is_still_the_stub(repo_root: str | Path) -> str | None:
    """The declared entrypoint's workspace-relative path while it is still the stub; else None.

    The dominant live failure was a served app that was still the scaffold's
    stub: everything the run drafted sat in files nothing served, and 31 of 35
    locked tests failed against the stub with no measurement ever saying so -
    the fixers chased criteria one by one and could not exit (Initiative K.3).
    The comparison is byte for byte against what `StackPack.render` produced
    for this project's names, which is exactly what the scaffold wrote.

    None - nothing to accuse - when the run has no contract, was not
    scaffolded by a pack, the pack declares no entrypoint or keeps the file
    itself, the rendered stub is unknown, or the file changed, went missing
    or cannot be read.
    """
    from app.stacks import contract, pack_named

    record = contract.read(repo_root)
    if not record or not record.get("scaffolded", True):
        return None
    # By the contract, so a proven custom setup's pack is found too (HR2.SS.6), not only a named pack.
    found = contract.the_pack(repo_root)
    pack = found[0] if found else None
    if not pack:
        return None
    declared = [str(e) for e in (getattr(pack, "entrypoint", "") or "", *(getattr(pack, "entrypoints", ()) or ())) if e]
    kept = getattr(pack, "kept_files", ()) or ()
    project = str(record.get("project") or "")
    title = str(record.get("title") or "")
    package = str(record.get("package") or "") or None
    try:
        rendered_files = pack.render(project, title, package)
    except (OSError, ValueError):
        return None
    for entrypoint in declared:
        if entrypoint in kept:
            continue
        # Declared with the package's placeholder, rendered with its name.
        path = pack.filled(entrypoint, project, title, package)
        rendered = rendered_files.get(path)
        if rendered is None:
            continue
        try:
            current = (Path(repo_root) / project / path).read_text(encoding="utf-8")
        except OSError:
            continue
        if current == rendered:
            return f"{project}/{path}"
    return None



def files_still_as_the_scaffold_wrote_them(repo_root: str | Path | None) -> frozenset[str]:
    """Workspace-relative paths of the pack's files that are still byte for byte what the scaffold wrote.

    A stub the scaffold wrote is not the product's file built: counted as built, a one-file service had half its
    planned files "built" before any work order ran, and fast delivery handed its first plan to a model. Empty
    when there is no pack, the run was not scaffolded, or nothing can be read. Never raises.
    """
    try:
        from app.stacks import contract

        record = contract.read(repo_root)
        found = contract.the_pack(repo_root)
        if not record or not found or not record.get("scaffolded", True):
            return frozenset()
        pack = found[0]
        project = str(record.get("project") or "")
        package = str(record.get("package") or "") or None
        rendered = pack.render(project, str(record.get("title") or ""), package)
        unchanged: set[str] = set()
        for relative, content in rendered.items():
            path = f"{project}/{relative}" if project else relative
            try:
                if (Path(str(repo_root)) / path).read_text(encoding="utf-8") == content:
                    unchanged.add(path)
            except (OSError, UnicodeDecodeError):
                continue
        return frozenset(unchanged)
    except Exception:  # noqa: BLE001 - nothing known as the scaffold's: every file counts as written
        logger.debug("Could not compare the workspace with the scaffold", exc_info=True)
        return frozenset()


def _served_entrypoints(repo_root: str | Path) -> tuple[str, list[str]]:
    """(the project folder, its pack's entrypoints as project-relative paths); ("", []) when unknown."""
    from app.stacks import contract, pack_named

    record = contract.read(repo_root) or {}
    found = contract.the_pack(repo_root)  # a proven custom setup's too (HR2.SS.6)
    pack = found[0] if found else None
    if not pack:
        return "", []
    project = str(record.get("project") or "")
    title = str(record.get("title") or "")
    package = str(record.get("package") or "") or None
    declared = [str(e) for e in (getattr(pack, "entrypoint", "") or "", *(getattr(pack, "entrypoints", ()) or ())) if e]
    return project, list(dict.fromkeys(pack.filled(e, project, title, package) for e in declared))


#: Folders that are never the product's own code.
_NOT_CODE = (
    "node_modules", ".venv", "venv", ".git", "dist", "build", "__pycache__", ".harness",
    "test-results", "playwright-report", "coverage", ".pytest_cache",
)
_FAMILIES = {
    "python": (".py",),
    "script": (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte"),
}


def _a_unit_test(name: str, pack: Any) -> bool:
    """Whether a file name is one the pack's unit runners collect (pack data, Initiative AO.10)."""
    from fnmatch import fnmatch

    names = (*(getattr(pack, "unit_test_names", ()) or ()), getattr(pack, "unit_pattern", "") or "")
    return any(glob and fnmatch(name, glob) for glob in names)


def _family(path: str) -> str:
    suffix = Path(path).suffix.lower()
    return next((name for name, suffixes in _FAMILIES.items() if suffix in suffixes), "")


def _second_copies(entrypoints: list[str], files: list[str]) -> list[tuple[str, str, str, list[str]]]:
    """(entrypoint, its folder, the copy, the copy's files) for each folder repeating two or more files of a served folder."""
    found = []
    for entrypoint in entrypoints:
        folder = Path(entrypoint).parent.as_posix()
        if folder in ("", "."):
            continue
        name = Path(folder).name
        served = {
            Path(f[len(folder) + 1:]).with_suffix("").as_posix()
            for f in files if f.startswith(folder + "/")
        }
        copies: dict[str, list[str]] = {}
        for f in files:
            if f.startswith(folder + "/"):
                continue
            parts = Path(f).parts
            for at in range(len(parts) - 1):
                if parts[at] != name:
                    continue
                rest = Path(*parts[at + 1:]).with_suffix("").as_posix()
                if rest in served:
                    copies.setdefault(Path(*parts[: at + 1]).as_posix(), []).append(f)
                break
        for copy, mirrored in sorted(copies.items()):
            if len(mirrored) >= 2:
                found.append((entrypoint, folder, copy, mirrored))
    return found


def folders_nothing_serves(repo_root: str | Path) -> list[str]:
    """The folders (relative to the workspace) that repeat files of a served folder and are never run. Never raises.

    The project memory and the stage's reading leave them to the end: they
    filled the memory beside the served copy and were read as though they
    were the product (Initiative AQ).
    """
    try:
        project, entrypoints = _served_entrypoints(repo_root)
        root = Path(repo_root) / project
        if not entrypoints or not root.is_dir():
            return []
        from app.acceptance import suite
        from app.analysis.walk import files_under

        acceptance = suite.directory(repo_root)
        files = [
            path.relative_to(root).as_posix()
            for path in files_under(root, _NOT_CODE)
            if _family(path.name) and not (acceptance and path.is_relative_to(acceptance))
        ]
        return [f"{project}/{copy}".strip("/") for _e, _f, copy, _m in _second_copies(entrypoints, files)]
    except Exception:  # noqa: BLE001
        return []


#: How many unreached files a finding names before it says how many more.
UNREACHED_NAMED = 8


def _modules_nothing_imports(root: Path, project: str, entrypoints: list[str], pack: Any) -> list[str]:
    """Each served folder's modules that no import from its entrypoint reaches, as findings; [] for a pack that loads code otherwise.

    Measured on one run: every test passed while the service ran from one
    `main.py` that redefined its models and routes, and the page from one
    `App.tsx` - the planned modules beside them, 59% of the product's lines,
    imported each other and nothing imported them. See
    `app.analysis.reachability`.
    """
    if not getattr(pack, "wired_by_imports", False):
        return []
    from app.analysis.reachability import unreached_modules

    problems = []
    for found in unreached_modules(
        root,
        entrypoints,
        lambda name: _a_unit_test(name, pack) or name in (getattr(pack, "test_helpers", ()) or ()),
        getattr(pack, "kept_files", ()) or (),
    ):
        named = ", ".join(f"`{project}/{f}`" for f in found.files[:UNREACHED_NAMED])
        more = f" and {len(found.files) - UNREACHED_NAMED} more" if len(found.files) > UNREACHED_NAMED else ""
        repeated = ""
        if found.repeats:
            copy, served, names = found.repeats
            shown = ", ".join(f"`{n}`" for n in names[:6])
            repeated = (
                f" `{project}/{copy}` defines {shown} again, as `{project}/{served}` does: two copies, "
                "and only the second runs."
            )
        problems.append(
            f"{len(found.files)} source file(s) ({found.lines} lines) under the served "
            f"`{project}/{Path(found.entrypoint).parts[0]}/` are imported by nothing the product runs "
            f"from `{project}/{found.entrypoint}`: {named}{more}.{repeated} Keep one copy - import "
            "these modules where the product starts and remove what they repeat, or remove them."
        )
    return problems


#: Source code only: a manifest, a page or a configuration file is loaded by the tools, not named by the code.
_SOURCE_SUFFIXES = frozenset({".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".py", ".go", ".rs", ".rb", ".java", ".kt",
                              ".php", ".cs", ".swift", ".dart", ".ex", ".exs"})
#: Folders whose files never load a template: installed dependencies, caches, reports.
_NOT_A_LOADER = ("node_modules", ".venv", "venv", "__pycache__", ".git", "dist", "build", "test-results", "coverage")


def _the_ways_a_file_is_named(relative: str) -> list[str]:
    """How another file would load `relative`: its path, its file name, its module path, a relative import."""
    path = PurePosixPath(relative)
    names = [relative, path.name]
    if path.suffix == ".py":
        module = ".".join(path.with_suffix("").parts)
        names += [module, f"from .{path.stem} ", f"from . import {path.stem}", f"import {path.stem}"]
        if path.stem in ("__init__", "__main__"):
            # A package marker is loaded by its folder's name, and `__main__` by `python -m` itself - no file names
            # it. Measured on one run: the release removed an untouched `__main__.py`, and `python -m` failed 19 of 19.
            return []
    else:
        names += [f"./{path.stem}'", f'./{path.stem}"', f"./{path.name}"]
    return names


def remove_untouched_templates_nothing_loads(repo_root: str | Path) -> list[str]:
    """Delete each pack source file still byte-equal to the pack's template that no other file names; the paths deleted.

    Harness review HR2.PR.4: 16 products shipped the browser pack's unchanged `src/main.js` beside the `app.js` the page
    loads, and one shipped a 150-line scaffold module nothing served. Only the harness's own file, unchanged, and only
    when no other file of the project names it by path, file name or module; kept files (the start script and the
    like) are never touched. Never raises.
    """
    try:
        from app.analysis.file_kinds import classify_file
        from app.stacks import contract

        root = Path(repo_root)
        found = contract.the_pack(root)
        if not found:
            return []
        pack, record = found
        project = str((record or {}).get("project") or "")
        base = root / project if project else root
        templates = pack.render(project, str((record or {}).get("title") or project))
        others: dict[Path, str] = {}
        for path in base.rglob("*"):
            if path.is_file() and not (set(path.relative_to(base).parts) & set(_NOT_A_LOADER)) and path.stat().st_size < 400_000:
                try:
                    others[path] = path.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    continue
        removed: list[str] = []
        for relative, template in templates.items():
            target = base / relative
            if relative in getattr(pack, "kept_files", ()) or classify_file(relative) != "application" \
                    or PurePosixPath(relative).suffix not in _SOURCE_SUFFIXES:
                continue
            if not target.is_file() or others.get(target) != template:
                continue
            names = _the_ways_a_file_is_named(relative)
            if not names or any(name in text for path, text in others.items() if path != target for name in names):
                continue
            target.unlink()
            removed.append(target.relative_to(root).as_posix())
        return removed
    except Exception:  # noqa: BLE001 - a template left behind is untidy, not wrong
        logger.debug("Could not look for untouched templates", exc_info=True)
        return []


def put_back_templates(repo_root: str | Path, removed: list[str]) -> list[str]:
    """Write back the pack templates `remove_untouched_templates_nothing_loads` removed (paths from the repo root).

    A template left behind is untidy, never wrong; a removal that broke the product is undone. Never raises.
    """
    try:
        from app.stacks import contract

        root = Path(repo_root)
        found = contract.the_pack(root)
        if not found or not removed:
            return []
        pack, record = found
        project = str((record or {}).get("project") or "")
        templates = pack.render(project, str((record or {}).get("title") or project))
        put: list[str] = []
        for relative, text in templates.items():
            path = (root / project / relative) if project else (root / relative)
            if path.relative_to(root).as_posix() in removed and not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
                put.append(path.relative_to(root).as_posix())
        return put
    except Exception:  # noqa: BLE001 - the gap stands as measured
        logger.debug("Could not put the removed templates back", exc_info=True)
        return []


#: An entry file this short is the pack's own stub, which the release removes (LF.717), not a second copy of the code.
_A_STUB_S_LINES = 20


def _entries_the_page_does_not_load(root: Path, project: str, entrypoints: list[str], pack: Any) -> list[str]:
    """A declared entry file of real size that the pack's own page does not load: the page runs other code.

    Measured on a run (hidden 10/10): the page ran its whole program in an inline script, while the 410-line
    `src/main.js` the pack declares was loaded by nothing - fixes were made in it, and all twelve changes the
    mutation check made to it went unnoticed. The page is the one the pack writes (an `.html` file of its files).
    """
    files = getattr(pack, "files", {}) or {}
    pages = [name for name in files if str(name).endswith(".html") and "{{" not in str(name)]
    found: list[str] = []
    for page in pages:
        target = root / page
        if not target.is_file():
            continue
        html = target.read_text(encoding="utf-8", errors="replace")
        # The scripts the pack's own page loads: what this page must load. A declared entry another module imports
        # (a framework's root component, imported by the page's script) is not the page's to load.
        loaded_by_the_template = re.findall(r"<script[^>]*\bsrc=[\"']\.?/?([^\"']+)[\"']", str(files.get(page) or ""))
        for entry in dict.fromkeys(loaded_by_the_template):
            path = root / entry
            if not entry.endswith((".js", ".mjs", ".ts", ".tsx", ".jsx")) or not path.is_file():
                continue
            if entry in html or Path(entry).name in html:
                continue
            lines = len(path.read_text(encoding="utf-8", errors="replace").splitlines())
            if lines < _A_STUB_S_LINES:
                continue
            found.append(
                f"`{project}/{page}` does not load `{project}/{entry}` ({lines} lines): the page runs other code, so "
                f"changes to `{project}/{entry}` change nothing anyone sees. Have the page load it "
                f"(`<script type=\"module\" src=\"{entry}\">`) and keep the program in that one file."
            )
    return found


def code_the_product_does_not_run(repo_root: str | Path) -> list[str]:
    """Code beside the served app that the product never runs, and unit tests that only test it. Never raises.

    Measured on one run: the drafted page sat in `frontend/src/` and the
    drafted service in `backend/app/` while the scaffold served `src/` and the
    package's `main.py`. Fixes were made in both trees - one fix rewrote a
    migration file nothing ran - and the unit tests imported the unserved
    service, so their result said nothing about the product the acceptance
    suite measured. Two findings, each decided from the files:

    - a folder that repeats the relative paths of two or more files in a served
      entrypoint's folder is a second copy nothing serves;
    - unit tests in an entrypoint's language, none of which names that
      entrypoint's folder, test other code.
    """
    try:
        project, entrypoints = _served_entrypoints(repo_root)
        root = Path(repo_root) / project
        from app.stacks import contract as _contract

        found_pack = _contract.the_pack(repo_root)
        page_problems = _entries_the_page_does_not_load(root, project, entrypoints, found_pack[0]) \
            if found_pack and root.is_dir() else []
        if not entrypoints or not root.is_dir():
            return page_problems
        from app.stacks import contract, pack_named

        found = contract.the_pack(repo_root)  # a proven custom setup's too (HR2.SS.6)
        pack = found[0] if found else None
        from app.acceptance import suite
        from app.analysis.walk import files_under

        acceptance = suite.directory(repo_root)
        files = [
            path.relative_to(root).as_posix()
            for path in files_under(root, _NOT_CODE)
            if _family(path.name) and not (acceptance and path.is_relative_to(acceptance))
        ]
        problems: list[str] = []
        for entrypoint, folder, copy, mirrored in _second_copies(entrypoints, files):
            problems.append(
                f"`{project}/{copy}/` repeats {len(mirrored)} files of the served `{project}/{folder}/` "
                f"(e.g. `{project}/{mirrored[0]}`), and nothing serves it: the product runs from "
                f"`{project}/{entrypoint}`. Change the served copy; the other is never built or run."
            )
        problems.extend(page_problems)
        problems.extend(_modules_nothing_imports(root, project, entrypoints, pack))

        for family in sorted({_family(e) for e in entrypoints} - {""}):
            tests = [f for f in files if _family(f) == family and _a_unit_test(Path(f).name, pack)]
            served_folders = {
                Path(e).parent.name for e in entrypoints
                if _family(e) == family and Path(e).parent.as_posix() not in ("", ".")
            }
            if not tests or not served_folders:
                continue
            # Fixtures count: a test can reach the app through a helper the pack names.
            helpers = [f for f in files if Path(f).name in (getattr(pack, "test_helpers", ()) or ())]
            texts = [(root / f).read_text(encoding="utf-8", errors="replace") for f in [*tests, *helpers]]
            if not any(re.search(rf"\b{re.escape(n)}\b", text) for n in served_folders for text in texts):
                problems.append(
                    f"The unit tests ({len(tests)} file(s), e.g. `{project}/{tests[0]}`) never name "
                    f"{', '.join(f'`{n}`' for n in sorted(served_folders))}, where the served code lives: "
                    "they test other code, and their result says nothing about the product. Point them "
                    "at the served code."
                )
        return problems
    except Exception:  # noqa: BLE001 - a check that cannot read the files accuses nothing
        logger.debug("Could not compare the served code with the rest", exc_info=True)
        return []


def sandbox_runner(repo_root: str | Path) -> Runner:
    """Run the harness's own commands: contained and recorded like a stage's.

    The environment is exactly a stage's - the sandbox gives every command a
    free port in `ACCEPTANCE_PORT`, so the smoke test proves the path the
    agents will take. It used to pass the port itself, and a configuration
    that only worked when given one passed the smoke test and failed every run
    an agent started. What differs is only that the guards steering an agent
    away from repeating itself do not apply: the harness's measurements are
    never withheld (see `sandbox._FOR_THE_HARNESS`), and these runs are used by
    the scaffold, the acceptance suite and CI alike.
    """
    from app.tools.sandbox import SandboxExecutor

    def run(argv: Sequence[str], category: str, working_directory: str) -> dict[str, Any]:
        if category in _MEASURING:
            # Whatever the harness measures, measured installed: a fixer's own
            # check after its fix - one acceptance file, or the unit run - went
            # through neither the suite's run nor CI's, and a manifest it had
            # fixed was measured uninstalled. See `contract.install_if_the_manifests_changed`.
            from app.stacks import contract

            contract.install_if_the_manifests_changed(repo_root, run)
        return SandboxExecutor.execute(
            list(argv),
            repo_root=str(repo_root),
            role_name="testing_specialist",
            category=category,
            working_directory=working_directory or None,
            for_the_harness=True,
        )

    return run


#: The categories of the harness's own commands that measure the product.
_MEASURING = frozenset({"test", "probe"})


def _exit_code(outcome: dict[str, Any]) -> int:
    if "error" in outcome and "returncode" not in outcome:
        return 1
    try:
        return int(str(outcome.get("returncode", "1")).strip() or 1)
    except ValueError:
        return 1


def _tail(outcome: dict[str, Any]) -> str:
    text = "\n".join(
        str(outcome.get(key) or "") for key in ("error", "stdout", "stderr") if outcome.get(key)
    )
    return text[-OUTPUT_TAIL_CHARS:]


_AN_ERROR_LINE = re.compile(r"\berror\b|\bfailed\b|exception", re.I)


def where_it_failed(output: str, limit: int = 1200) -> str:
    """The first line that names an error, the two after it, and the output's last lines.

    A tool's last lines are often its boilerplate. Measured on one run: an
    install failed on "Multiple top-level packages discovered in a flat-layout",
    and the record kept the last 800 characters - which began "...covery." and
    went on through pip's advice and its note that the error came from a
    subprocess - so neither the stage nor the decision record had the cause.
    """
    lines = [line.rstrip() for line in str(output or "").splitlines() if line.strip()]
    if not lines:
        return ""
    # The most telling of the lines that name an error, by length: a tool's
    # generic ones ("subprocess-exited-with-error", "finished with status
    # 'error'") are short, and the one that says what went wrong is not.
    named = [i for i, line in enumerate(lines) if _AN_ERROR_LINE.search(line)]
    tail = lines[-6:]
    first = max(named, key=lambda i: (len(lines[i]), -i)) if named else None
    if first is None or first >= len(lines) - 6:
        return "\n".join(lines[-12:])[-limit:]
    head = lines[first:first + 3]
    return ("\n".join(head) + "\n...\n" + "\n".join(line for line in tail if line not in head))[:limit]


def _step(steps: list, argv: Sequence[str], outcome: dict[str, Any]) -> int:
    code = _exit_code(outcome)
    steps.append({"command": " ".join(argv), "exit_code": code, "output": _tail(outcome)})
    return code


def _unproven(
    root: Path, pack: StackPack, project: str, title: str, package: str | None, result: ScaffoldResult
) -> ScaffoldResult:
    """`result`, after recording the pack its files came from as not proven.

    The files are on disk, written from this pack, and the run's tests will be
    written for its runners: without a contract the pack's checks of those
    tests were all off. Recorded as not scaffolded, nothing in it is the
    harness's to keep or put back - a setup that failed its own smoke test is
    the agents' to repair. See `contract.scaffolded`.
    """
    try:
        contract.write(root, pack, project, title, package, scaffolded=False)
    except OSError:
        logger.debug("Could not record the unproven scaffold", exc_info=True)
    return result


def already_set_up(project_root: Path, pack: StackPack) -> bool:
    """Whether the project already has this pack's manifest - a seeded codebase."""
    manifests = [name for name in pack.files if "/" not in name and name in {
        "package.json", "pyproject.toml", "requirements.txt", "go.mod", "Cargo.toml",
    }]
    return any((project_root / name).exists() for name in manifests)



def _this_scaffold_s_own(repo_root: Path, pack: StackPack, project: str) -> bool:
    """Whether the manifest there is this pack's own scaffold of this project, written and not yet proven.

    The contract is recorded, unproven, right after the files are written and
    before the first install. A second attempt - the node's retry, or the same
    stage resumed after the worker was restarted mid-install - found the first
    attempt's manifest, took it for a seeded codebase and refused: the retry
    could never succeed, and one run failed at its scaffold because a deploy
    restarted the worker during it. A seeded codebase has no such contract.
    """
    from app.stacks import contract as _contract

    record = _contract.read(repo_root)
    return bool(record) and record.get("pack") == pack.name and record.get("project") == project \
        and not _contract.scaffolded(record)

def make_a_script_executable(target: Path, content: str) -> None:
    """A file the pack writes that starts with `#!` is a script: it is run by its name, so it can be.

    Measured: a pack's `start.sh` was written without the execute bit, a fixer for the criterion "the project has a
    start.sh that starts the service" rewrote it to get one, and its rewrite replaced the pack's command with one that
    only worked inside the test run's environment.
    """
    if content.startswith("#!"):
        try:
            target.chmod(target.stat().st_mode | 0o111)
        except OSError:
            pass


#: Programs that run a project's commands through Node.
_NODE_PROGRAMS = frozenset({"npm", "npx", "node", "yarn", "pnpm"})


def _open_the_pack_s_toolchains(root: Path, pack: StackPack, project: str, package: str | None) -> None:
    """Add the pack's language, and Node when its commands use it, to the toolchains pinned for this run. Never raises.

    The pin was made only from an earlier stage's naming of the stack; measured on one run it left no marker, and the
    chosen pack's own `dotnet restore` was refused by the sandbox's allowlist four times in 50 ms.
    """
    try:
        from app.tools.sandbox import pin_project_stack, project_stack

        commands = pack.commands(project, package)
        argvs = [argv for value in commands.values()
                 for argv in (value if value and isinstance(value[0], (list, tuple)) else [value]) if argv]
        node = any(Path(str(argv[0])).name in _NODE_PROGRAMS for argv in argvs)
        pin_project_stack(root, *project_stack(root), pack.language, *(["javascript"] if node else []))
    except Exception:  # noqa: BLE001 - the sandbox keeps what was pinned before
        logger.debug("Could not open %s's toolchains", pack.name, exc_info=True)


def scaffold(
    repo_root: str | Path,
    pack: StackPack,
    project: str,
    title: str,
    *,
    run: Runner | None = None,
    package: str | None = None,
) -> ScaffoldResult:
    """Scaffold `pack` into `<repo_root>/<project>` and prove it works.

    `package` is the importable name the brief gives the product, when it
    gives one (`app.stacks.stated_module`); otherwise it is derived from the
    project directory's name.
    """
    root = Path(repo_root)
    project_root = root / project
    result = ScaffoldResult(ok=False, pack=pack.name, project=project)
    if already_set_up(project_root, pack) and not _this_scaffold_s_own(root, pack, project):
        result.problem = f"{project}/ already has a project manifest; it is built on as it is."
        return result
    _open_the_pack_s_toolchains(root, pack, project, package)
    run = run or sandbox_runner(root)

    project_root.mkdir(parents=True, exist_ok=True)
    for relative, content in pack.render(project, title, package).items():
        target = project_root / relative
        if target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        make_a_script_executable(target, content)
    # Recorded before the first command, as not yet proven: the sandbox reads
    # the pack's needs from it (`sandbox._process_memory`), and a toolchain
    # that needs more than every pack gets failed its own smoke test without.
    _unproven(root, pack, project, title, package, result)
    # A dependency release known to break what the requirements declare is held back before the first install
    # (`held_back`, LF.2076): the scaffold would otherwise install it and the run fail inside the framework.
    from app.stacks import held_back

    held_back.apply(project_root, pack.commands(project, package)["install"])

    for argv in pack.commands(project, package)["install"]:
        code = _step(result.steps, argv, run(argv, "install", project))
        if code != 0:
            # One retry: a registry hiccup is the commonest cause, and it passes.
            code = _step(result.steps, argv, run(argv, "install", project))
        if code != 0:
            said = " ".join(str(result.steps[-1].get("output") or "").split())[-400:] if result.steps else ""
            result.problem = f"`{' '.join(argv)}` failed in {project}/." + (f" It said: {said}" if said else "")
            return _unproven(root, pack, project, title, package, result)
    from app.stacks import contract as _contract

    _contract.installed(root)

    smoke = pack.rendered_smoke_files(project, title, package)
    for relative, content in smoke.items():
        target = project_root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    _contract.warm_up(pack.commands(project, package), run, project)
    try:
        commands = pack.commands(project, package)
        for label, argv, report in (
            ("unit", commands["unit_test"], pack.unit_report),
            ("acceptance", commands["acceptance_test"], pack.acceptance_report),
        ):
            junit.clear(project_root / report)
            code = _step(result.steps, argv, run(argv, "test", project))
            parsed = junit.read(project_root / report)
            if code != 0 or not parsed.found or parsed.passed < 1 or parsed.failed:
                # One retry, as for the install. Measured on one run, started a
                # minute after the worker was recreated: the acceptance smoke
                # test failed once (0 passed, 1 failed) on a pack every other
                # run proves, the scaffold was left to the agents, and its
                # files stayed with no contract behind them - "the harness
                # keeps this" in their own comments, and nothing kept them. A
                # later sprint's tester then switched the next sprint's tests
                # off in the runner configuration, and nothing put it back.
                junit.clear(project_root / report)
                code = _step(result.steps, argv, run(argv, "test", project))
                parsed = junit.read(project_root / report)
            if code != 0 or not parsed.found or parsed.passed < 1 or parsed.failed:
                result.problem = (
                    f"The {label} smoke test did not pass through `{' '.join(argv)}` "
                    f"(exit {code}, {parsed.passed} passed, {parsed.failed} failed, "
                    f"report {'found' if parsed.found else 'missing'})."
                )
                return _unproven(root, pack, project, title, package, result)
    finally:
        for relative in smoke:
            (project_root / relative).unlink(missing_ok=True)
        for report in (pack.unit_report, pack.acceptance_report, pack.runtime_report):
            if report:
                junit.clear(project_root / report)
        if pack.evidence_dir:
            shutil.rmtree(project_root / pack.evidence_dir, ignore_errors=True)

    contract.write(root, pack, project, title, package)
    try:
        from app.tools.version_control import commit_all

        commit_all(root, f"Scaffold: {pack.title}")
    except Exception:  # noqa: BLE001 - history is a convenience, not the scaffold
        logger.debug("Could not commit the scaffold", exc_info=True)
    result.ok = True
    return result


def prove_the_golden_example(
    repo_root: str | Path,
    pack: StackPack,
    project: str,
    title: str,
    *,
    run: Runner | None = None,
    package: str | None = None,
) -> tuple[bool, str]:
    """Write the pack's golden example over a scaffolded project and run its unit command: (passed, why not).

    For the pack check only (`scripts/loop/verify_packs.py`), on a throwaway workspace the scaffold just proved: the
    example is shown to every stage as code that compiles on the pinned versions (`contract.reference_code`), so a
    version bump that breaks it must fail the check rather than teach the run a wrong API. A pack with no example
    passes.
    """
    if not pack.golden_example:
        return True, ""
    root = Path(repo_root)
    project_root = root / project
    run = run or sandbox_runner(root)
    for relative, content in pack.filled_files(pack.golden_example, project, title, package).items():
        target = project_root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    argv = pack.commands(project, package)["unit_test"]
    junit.clear(project_root / pack.unit_report)
    outcome = run(argv, "test", project)
    code = _exit_code(outcome)
    parsed = junit.read(project_root / pack.unit_report)
    if code != 0 or not parsed.found or parsed.passed < 1 or parsed.failed:
        return False, (f"The golden example's unit tests did not pass through `{' '.join(argv)}` (exit {code}, "
                       f"{parsed.passed} passed, {parsed.failed} failed, report "
                       f"{'found' if parsed.found else 'missing'}): {where_it_failed(_tail(outcome))}")
    # And clean under the compile check the stages' writes get (`compiler_check`): an example its own checker reports
    # on would put the same finding beside every write that copies it - PHPStan, for one, reads more than its tests.
    from app.analysis import compiler_check

    written = [f"{project}/{relative}" if project else relative for relative in pack.golden_example]
    reported = compiler_check.findings(root, project, written, run=run)
    if reported:
        listed = "; ".join(f"{item.get('file')}:{item.get('line')} {item.get('message')}" for item in reported[:5])
        return False, f"The golden example passes its tests, but the compile check reports: {listed}"
    return True, ""
