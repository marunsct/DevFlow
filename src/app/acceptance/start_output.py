"""When the suite cannot reach the product, the harness starts it briefly and keeps what it wrote.

Measured on one run: a test the QA stage wrote started the server itself and threw its output away, so the defect said
only "Server did not start in time" through three fix rounds; the cause was a syntax error in the product's SQL, there
to read by simply running it. The helper the harness keeps reports its own service's last words; a test's own way of
starting one, or a suite that errors at setup, reports nothing.

So: the project's own start command, through the sandbox as every harness command goes, ended by the sandbox's short
time limit for the `start` category (a service does not exit by itself; no process is signalled from here). What it
wrote goes into the run's `server_log`, which the defects carry.

A project with no stack pack still has what it can say itself: its `start.sh`, its manifest's start script, a
`Procfile`, a `Makefile` target, or a conventional entry file by language (`_ENTRY_FILES`).
"""
from __future__ import annotations

import json
import logging
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

#: How what it wrote opens, in `server_log` and in a defect; what finds it there again.
START_MARK = "The harness started the product itself, with its own start command"
#: What the paragraph says of a product that ran on until the limit ended it.
STILL_RUNNING = "it was still running after"
#: How much of what it wrote is kept: the end of it, where a fatal error is.
MOST_OUTPUT = 2_000
#: The sandbox's category for this command: its time limit is `sandbox.TIMEOUTS["start"]`.
CATEGORY = "start"
#: The exit code of a command the sandbox stopped at its limit.
_TIMED_OUT = 124

#: A whole suite failing at its setup, in the words the runners use, or finding nothing listening.
_AT_SETUP = re.compile(r"failed on setup|error at setup|at setup of|\bbefore(?:All|Each)\b|\bbefore (?:all|each)\b|\bfixture\b|"
                       r"ECONNREFUSED|Connection refused|connect: connection refused", re.I)

#: A file whose presence names how the project runs, when it says nothing itself; first found wins.
_ENTRY_FILES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("manage.py", ("python3", "manage.py", "runserver", "--noreload")),
    ("app.py", ("python3", "app.py")),
    ("main.py", ("python3", "main.py")),
    ("server.py", ("python3", "server.py")),
    ("src/main.py", ("python3", "src/main.py")),
    ("server.js", ("node", "server.js")),
    ("index.js", ("node", "index.js")),
    ("app.js", ("node", "app.js")),
    ("src/server.js", ("node", "src/server.js")),
    ("src/index.js", ("node", "src/index.js")),
    ("main.go", ("go", "run", ".")),
    ("src/main.rs", ("cargo", "run")),
)
#: `Makefile` targets that mean "run it".
_A_MAKE_TARGET = re.compile(r"^(start|run|serve):", re.M)
#: A process type in a `Procfile` that serves.
_A_PROCFILE_LINE = re.compile(r"^web:\s*(.+)$", re.M)
#: Kinds of product that have nothing to start.
_NOTHING_TO_START = frozenset({"cli", "library"})


def _with_its_python(project: Path, argv: tuple[str, ...]) -> list[str]:
    """`argv`, on the project's own Python when it has one: the system's has none of its dependencies."""
    if argv[0] == "python3" and (project / ".venv" / "bin" / "python").exists():
        return [".venv/bin/python", *argv[1:]]
    return list(argv)


def has_nothing_to_start(found: tuple[Any, dict[str, Any]]) -> bool:
    """Whether the recorded product is a library or a command: by its pack's kind or by the run's own kind.

    The run's own kind is recorded beside a proven setup (`custom_setup.prove`). Measured on one library run: the
    setup replayed from a service run declared a service and left a `start.sh`, and every green suite run started
    it to the time limit (9 starts, 3 minutes) where its sibling on the library pack started nothing.
    """
    pack, record = found
    kinds = {str(getattr(pack, "kind", "") or ""), str((record or {}).get("product_kind") or "")}
    return bool(kinds & _NOTHING_TO_START)


def command_for(repo_root: str | Path) -> tuple[list[str], str] | None:
    """(the project's start command, the project directory from the workspace), or None when it says of none. Never raises."""
    try:
        from app.acceptance import suite
        from app.stacks import contract

        found = contract.the_pack(repo_root)
        if found and has_nothing_to_start(found):
            return None
        where = suite.location(repo_root)
        project_name = where[0] if where else ""
        project = Path(repo_root) / project_name
        stated = _a_stated_start(project)
        if stated:
            return stated, project_name
        for name, argv in _ENTRY_FILES:
            if (project / name).is_file():
                return _with_its_python(project, argv), project_name
        return None
    except Exception:  # noqa: BLE001 - nothing known to run
        logger.debug("Could not find the project's start command", exc_info=True)
        return None


def _a_stated_start(project: Path) -> list[str] | None:
    """The start the project states itself: its `start.sh`, its manifest's start script, a `Procfile`'s web process
    or a `Makefile` target; None when it states none."""
    if (project / "start.sh").is_file():
        return ["sh", "start.sh"]
    if (project / "package.json").is_file():
        data = json.loads((project / "package.json").read_text(encoding="utf-8"))
        scripts = data.get("scripts") if isinstance(data, dict) else None
        if isinstance(scripts, dict) and str(scripts.get("start") or "").strip():
            return ["npm", "start"]
    if (project / "Procfile").is_file():
        line = _A_PROCFILE_LINE.search((project / "Procfile").read_text(encoding="utf-8", errors="replace"))
        if line:
            return ["sh", "-c", line.group(1).strip()]
    if (project / "Makefile").is_file():
        target = _A_MAKE_TARGET.search((project / "Makefile").read_text(encoding="utf-8", errors="replace"))
        if target:
            return ["make", target.group(1)]
    return None


#: Kinds of product that are a page and nothing more: no server of their own beyond serving their files.
_A_PAGE_ONLY = frozenset({"browser_app"})
#: The page a browser opens first in a folder of files.
PAGE_FILE = "index.html"
#: How many folders below the project the page is looked for when the project's own folder has none.
_PAGE_DEPTH = 2


def page_served_as_files(repo_root: str | Path) -> str | None:
    """The folder, from the workspace, whose `index.html` is the product, when the product is a page with no server
    of its own (by its pack's kind and the run's own) and states no start of its own; None otherwise. Never raises.

    Its user opens the page's files, so they are served as they are. Measured on a preview of a page-only product
    whose setup stated no start: `command_for` fell to its entry-file guess and started the page's own script as a
    server, which ended at once ("the product stopped by itself with exit code 0"), so no page was ever shown.
    """
    try:
        from app.acceptance import suite
        from app.stacks import contract

        found = contract.the_pack(repo_root)
        if not found:
            return None
        pack, record = found
        kinds = {str(getattr(pack, "kind", "") or ""), str((record or {}).get("product_kind") or "")} - {""}
        if not kinds or not kinds <= _A_PAGE_ONLY:
            return None
        where = suite.location(repo_root)
        project_name = where[0] if where else ""
        project = Path(repo_root) / project_name
        if _a_stated_start(project):
            return None
        skipped = {str(getattr(pack, name, "") or "") for name in ("unit_dir", "acceptance_dir", "evidence_dir")}
        folder = _the_page_folder(project, skipped - {""})
        if folder is None:
            return None
        relative = folder.relative_to(Path(repo_root)).as_posix()
        return "" if relative == "." else relative
    except Exception:  # noqa: BLE001 - started as `command_for` says, as before
        logger.debug("Could not tell whether the product is a page served as its files", exc_info=True)
        return None


def _the_page_folder(project: Path, skipped: set[str]) -> Path | None:
    """The project's own folder when it holds the page, else the shallowest folder below it that does, leaving out
    what a tool filled, hidden folders and the test folders."""
    from app.stacks.languages import NOT_THE_PRODUCT

    if (project / PAGE_FILE).is_file():
        return project
    level = [project]
    for _ in range(_PAGE_DEPTH):
        below = sorted(child for folder in level for child in folder.iterdir()
                       if child.is_dir() and not child.is_symlink() and not child.name.startswith(".")
                       and child.name not in NOT_THE_PRODUCT and child.name not in skipped)
        found = [child for child in below if (child / PAGE_FILE).is_file()]
        if found:
            return found[0]
        level = below
    return None


def _data_variable(repo_root: str | Path) -> str:
    from app.stacks import contract

    found = contract.the_pack(repo_root)
    return str(getattr(found[0], "data_dir_env", "") or "DATA_DIR") if found else "DATA_DIR"


def _execute(repo_root: str | Path, argv: list[str], project: str, env: dict[str, str]) -> dict[str, Any]:
    """Through the sandbox, like the harness's other commands; the sandbox's time limit is what ends it."""
    from app.tools.sandbox import SandboxExecutor

    return SandboxExecutor.execute(
        argv, repo_root=str(repo_root), role_name="testing_specialist", category=CATEGORY, extra_env=env,
        working_directory=project or None, for_the_harness=True,
    )


#: Where the product is copied to be started as it is delivered: a folder under another name, inside the workspace.
AS_DELIVERED = ".harness/as-delivered"


def _as_delivered(repo_root: Path, project: str) -> str:
    """A copy of the project under the name `product`, hard-linked, for the start to run from; its path from the root.

    Measured on one run: a start script imported the application through the project folder's own name. Started
    from that folder it ran; the benchmark's copy under another name, which is what a customer unpacks, could not
    import it, and no hidden test ran. A hard link per file makes the copy cheap; `DATA_DIR` points elsewhere.
    """
    base = repo_root / AS_DELIVERED
    shutil.rmtree(base, ignore_errors=True)
    copy = base / "product"

    def link(source: str, target: str) -> None:
        try:
            os.link(source, target)
        except OSError:
            shutil.copy2(source, target)

    shutil.copytree(repo_root / project, copy, symlinks=True, copy_function=link)
    return copy.relative_to(repo_root).as_posix()


def _the_restored_packages(repo_root: str | Path) -> dict[str, str]:
    """{the toolchain's cache variable: the cache the install filled} when the project's language keeps one under the
    home and the install filled it; {} otherwise. A stranger installs first, with a network; this stands for that, so
    the start from an empty home does not restore again from a source the start has no network to reach."""
    try:
        from app.stacks import contract
        from app.stacks.languages import language

        found = contract.the_pack(repo_root)
        row = language(str(getattr(found[0], "language", "") or "")) if found else None
        if row is None or not isinstance(row.package_cache, tuple) or not row.package_cache:
            return {}
        variable, folder = row.package_cache
        cache = Path(repo_root) / ".agent-home" / folder
        return {variable: str(cache)} if cache.is_dir() else {}
    except Exception:  # noqa: BLE001 - the start runs as it did
        return {}


def _it_restores_when_it_starts(repo_root: str | Path) -> bool:
    """Whether the project's language restores its packages when its usual start command runs. Never raises."""
    try:
        from app.stacks import contract
        from app.stacks.languages import language

        found = contract.the_pack(repo_root)
        row = language(str(getattr(found[0], "language", "") or "")) if found else None
        return row is not None and row.restores_when_it_starts is True
    except Exception:  # noqa: BLE001 - no network, as before
        return False


def what_it_wrote(repo_root: str | Path) -> str:
    """A paragraph for `server_log`: how the project's own start command ended and what it wrote; "" when none could run. Never raises."""
    data = ""
    try:
        command = command_for(repo_root)
        if command is None:
            return ""
        argv, project = command
        from app.tools.sandbox import _a_free_port, timeout_for

        data = tempfile.mkdtemp(prefix="start-output-")
        stranger = tempfile.mkdtemp(prefix="start-home-")
        try:
            where = _as_delivered(Path(repo_root), project)
        except OSError:
            where = project  # a copy that cannot be made: started where it is, as before
        # As a stranger starts it: a fresh home and the plain PATH. The sandbox puts the project's virtualenv first on
        # every command's PATH and keeps a bare install in the agent's home; measured, a `start.sh` running a bare
        # `python3` started here and nowhere else - hidden 0 of 9 with a green suite.
        from app.acceptance import own_start_listening
        from app.tools.sandbox import with_a_stranger_s_network

        # Ended once it has listened and run on a while, not at the limit (`OWN_START_ENDS_WHEN_IT_LISTENS`, OR.17).
        watching = own_start_listening.enabled()
        run = own_start_listening.watched(repo_root, argv, where, timeout_for(CATEGORY, repo_root)) if watching else argv
        with with_a_stranger_s_network(_it_restores_when_it_starts(repo_root)):
            outcome = _execute(repo_root, run, where, {
                "PORT": str(_a_free_port()), "HOST": "127.0.0.1", _data_variable(repo_root): data,
                "HOME": stranger, "PATH": os.environ.get("PATH", ""), **_the_restored_packages(repo_root),
            }) or {}
        try:
            code = int(str(outcome.get("returncode")).strip())
        except ValueError:
            return ""  # refused, or never started: it says nothing of the product
        wrote = "\n".join(str(outcome.get(k) or "").strip() for k in ("stdout", "stderr") if str(outcome.get(k) or "").strip())
        how = (f"{STILL_RUNNING} {timeout_for(CATEGORY, repo_root)} seconds, when it was ended" if code == _TIMED_OUT
               else f"it stopped by itself with exit code {code}")
        ended = own_start_listening.listened(wrote) if watching and code == 0 else None
        if ended is not None:
            wrote, after, held = ended
            how = (f"it listened on its port {after:g} seconds after it started, and {STILL_RUNNING} {held} more "
                   "seconds, when it was ended")
        from app.acceptance.what_went_wrong import shown

        return f"{START_MARK} (`{' '.join(argv)}`): {how}. It wrote:\n{shown(wrote, MOST_OUTPUT) or '(nothing)'}"
    except Exception:  # noqa: BLE001 - the defect goes out as it was
        logger.debug("Could not start the product to see what it writes", exc_info=True)
        return ""
    finally:
        if data:
            shutil.rmtree(data, ignore_errors=True)
        shutil.rmtree(locals().get("stranger") or "", ignore_errors=True)
        shutil.rmtree(Path(repo_root) / AS_DELIVERED, ignore_errors=True)
        try:
            from app.acceptance import own_start_listening

            own_start_listening.done(repo_root)
        except OSError:
            pass


def what_proves_the_start(repo_root: str | Path) -> str:
    """How the harness itself proved the product starts its own way, at the last locked suite run; "" when it did not.

    Every green run of the locked suite started the product with its own start command, a free `PORT` and a fresh
    data folder, reached it there, and then started it again as a stranger from the delivered copy
    (`suite._the_product_s_own_start`, which fails the run when that start stops). So a green run with no problem, on a
    product that is started at all, proves its start script and port. Never raises.
    """
    try:
        from app.acceptance import suite
        from app.stacks import contract

        found = contract.the_pack(repo_root)
        if found is None or has_nothing_to_start(found) or not suite.is_locked(repo_root):
            return ""
        command = command_for(repo_root)
        last = suite.last_result(repo_root) or {}
        if command is None or not last.get("ran") or last.get("problem"):
            return ""
        if int(last.get("passed") or 0) < 1 or int(last.get("failed") or 0) > 0:
            return ""
        return (f"every locked test ran against the product started with `{' '.join(command[0])}`, a free `PORT` and "
                f"a fresh `{_data_variable(repo_root)}`, and {int(last['passed'])} passed; its own start from the "
                "delivered copy did not stop")
    except Exception:  # noqa: BLE001 - unproven, as before
        logger.debug("Could not read whether the harness's start proved the product", exc_info=True)
        return ""


def how_it_is_used_fails(repo_root: str | Path) -> str:
    """What the pack's way of using a product with nothing to start said, when it failed; "" otherwise. Never raises."""
    try:
        from app.acceptance import suite
        from app.stacks import contract

        found = contract.the_pack(repo_root)
        where = suite.location(repo_root)
        if found is None or where is None or not found[0].how_it_is_used:
            return ""
        # The package the project holds when it is not the recorded one: a setup's builders chose its folder (LF.2094).
        from app.stacks import package_on_disk

        package = package_on_disk(repo_root, where[0], str(found[1].get("package") or ""))
        argv = [part.replace("{{package}}", package) for part in found[0].how_it_is_used]
        outcome = _execute(repo_root, argv, where[0], {}) or {}
        try:
            code = int(str(outcome.get("returncode")).strip())
        except ValueError:
            return ""  # refused, or never run: it says nothing of the product
        if code in (0, _TIMED_OUT):
            return ""
        wrote = "\n".join(str(outcome.get(k) or "").strip() for k in ("stdout", "stderr") if str(outcome.get(k) or "").strip())
        return (
            f"`import {package}` from the project folder, as its user would, finds no code there (exit code {code}), "
            f"though the suite's way of reaching it passed. The package's files belong in `{package}/` inside the "
            f"project, not at the project's top. {wrote[-MOST_OUTPUT:]}"
        ).strip()
    except Exception:  # noqa: BLE001 - the run stands without it
        logger.debug("Could not use the product as its user would", exc_info=True)
        return ""


def in_text(text: str) -> str:
    """The paragraph `what_it_wrote` made, from a `server_log` or a defect's text; "" when it is not there."""
    said = str(text or "")
    at = said.rfind(START_MARK)
    return said[at:at + MOST_OUTPUT + 400].strip() if at >= 0 else ""


def the_suite_could_not_reach_it(result: Any) -> bool:
    """Whether this run of the suite says the product did not start, or the whole suite errored at its setup."""
    from app.acceptance import suite

    if str(getattr(result, "problem", "") or "").startswith(suite.PRODUCT_DID_NOT_START):
        return True
    tests = list(getattr(getattr(result, "report", None), "tests", None) or ())
    if not tests:
        return int(getattr(result, "exit_code", 0) or 0) != 0
    failed = [t for t in tests if t.outcome == "failed"]
    if any(suite._NEVER_STARTED.search(t.message or "") for t in failed):
        return True  # one test's own way of starting it, with the rest of the suite fine
    return bool(failed) and not any(t.outcome == "passed" for t in tests) and all(
        _AT_SETUP.search(t.message or "") for t in failed)


def add_to(repo_root: str | Path, result: Any) -> None:
    """Add what the start wrote to `result.server_log`, for a locked suite that could not reach the product. Never raises.

    Not before the lock: nothing is built yet, and QA's rounds have no fixer to tell. Once per version of the product:
    the same product wrote the same thing a moment ago. One message of the suite's own is asked about too, and also while
    a locked suite is being repaired (the product exists then): the finding it may become needs what the start did.
    """
    try:
        from app.acceptance import suite
        from app.acceptance.unstable import unchanged_since_the_suite_measured

        locked = suite.is_locked(repo_root)
        its_own = (locked or suite.is_being_repaired(repo_root)) and suite.a_message_of_the_suite_s_own(repo_root, result)
        if not its_own and not (locked and the_suite_could_not_reach_it(result)):
            return
        kept = in_text(str((suite.last_result(repo_root) or {}).get("server_log") or ""))
        wrote = kept if kept and unchanged_since_the_suite_measured(repo_root) else what_it_wrote(repo_root)
        if wrote and wrote not in str(result.server_log or ""):
            result.server_log = "\n".join(part for part in (str(result.server_log or ""), wrote) if part)
    except Exception:  # noqa: BLE001 - the run stands without it
        logger.debug("Could not add what the start wrote", exc_info=True)


__all__ = ["PAGE_FILE", "START_MARK", "STILL_RUNNING", "add_to", "command_for", "has_nothing_to_start",
           "how_it_is_used_fails", "in_text", "page_served_as_files", "the_suite_could_not_reach_it", "what_it_wrote",
           "what_proves_the_start"]
