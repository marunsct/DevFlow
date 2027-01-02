"""At release the product is started from its README alone and its CI file's test command is run, as a stranger would.

Launch plan L4. Every check the release makes starts the product the harness's way: `start.sh` with `PORT` and a fresh
`DATA_DIR` handed to it. A stranger has the README and the CI file. Measured on delivered products: one service's
README start line failed as written, because the README never said to set `DATA_DIR` and the service raised at start
without it; one product's CI file ran 20 failing unit tests, so its first push was red. Both were "delivered".

Here, once the release files are written:

- **The start.** The README's own start line (the line the README says starts the product, in a shell block; the
  harness's own README says it in a block of its own) runs with the lines before it in its block that set a variable
  or change folder, and nothing else: `PORT` is the one value given, as the harness gives every start (a port the
  README writes out is replaced by that one, so two runs never collide). No `DATA_DIR`, no other variable: a value the
  README does not say how to set is not set. A place the README leaves to the reader (`DATA_DIR=<dir>`), or writes
  as an absolute path the replaying user cannot write (`DATA_DIR=/var/lib/...`), gets a fresh temporary folder, as a
  stranger would choose one (LF.2129, LF.2137). Its health route, else the first route the contract lists, else `/`,
  must answer - on `PORT`, or, for a service that ignores `PORT` and prints the address it listens on
  (`http://localhost:3000`), on that printed port, as a stranger opens it (LF.2197). A service whose README names no
  start line fails. Start lines that change folder (`cd X`) run from where
  a stranger would run them: the README's own folder when `X` is there, else the nearest folder above it, up to the
  root of what ships, where it is (a project README saying `cd <project> && ./start.sh` is read from the clone's root);
  a `cd` that resolves from none of them fails as written (LF.2146). So do start lines naming a relative path not
  found from there (`bash <project>/start.sh`): they run from the first of those folders where every path they name
  that is found anywhere is found; a path found from none of them decides nothing (LF.2149).
- **A fresh install (LF.2075).** The start runs in a fresh checkout of what ships - the files git tracks in the
  project, nothing any install or build put there - after the pack's own install commands (the README's install
  lines) ran in it, with the network an install has. Measured on a delivered Python service: the start was replayed
  in the run's own workspace, on the packages installed at the start of the run, and passed; a package the service's
  framework brings had a new release published six minutes before the release, which every fresh install then took,
  and every request a user made answered 500. An install that exits non-zero on the fresh checkout is a gap that blocks
  (a stranger cannot install the product); one the sandbox could not run leaves the start to be replayed in the
  workspace, as before. One the replay's own network stopped - a host not resolved (`unmeasured.why`), or a fetch cut
  off (`unmeasured.a_fetch_cut_off`: a connection refused or reset, a proxy refusing the tunnel, a fetch cancelled) -
  is the replay's limit, not the product's: the start is replayed in the workspace and the release says the fresh
  install was not checked (`INSTALL_NOT_CHECKED`, a note), naming the fetch (LF.2394). Measured on a guestbook service,
  9 of 9 hidden tests: a native module's build fetched its runtime's headers from a host the egress proxy did not
  hold, and the run was "not deliverable" for it alone. The checkout is removed afterwards.
- **The CI file.** The test steps of the product's CI workflow (`.github/workflows`), as written: the step that is the
  pack's unit test command, or, in a CI file the product wrote itself, each step that names a test. The acceptance
  suite's step is not run again, whatever options it is written with: the release has just run the locked suite. A
  unit run of the
  unchanged product with the same command stands (MEASURE_ONCE).

When the pack's unit step fails beside a locked suite that passed in full, the unit tests failing in it are set aside
as the run sets aside any unit test failing beside a green suite (`unit_test_quarantine`: their files leave the test
folder, so the CI file no longer runs them, and the release names each with its first failure line), and the step
runs once more: measured on a service run, 26 tests of one class set aside by name stayed in the test folder, and the
CI file's `mvn test` failed on them, so a product that passed every hidden test was refused. A failing test whose file
also holds tests that pass is marked skipped in that file instead, where its framework has a known marker (LF.1991).
A step that still fails, or a failure the quarantine cannot name to a file or mark, stays a gap that blocks. A step
that fails again only on data its first run wrote into the product's own folder (the release's own rule for the run's
data) runs once more without it, and the release says the tests leave data behind and what failed on it (LF.2022).

The data either writes into the product's own data folder is removed afterwards, by the release's own rule for the
run's data (LF.2062): a start with no `DATA_DIR` keeps it under `data` in the project, the kept start file's default.

What fails is a gap (`STRANGER_REPLAY_FAILS`): it blocks, except a README start line that fails before the product
answers or no start line named, known defects (LF.2203); a step the sandbox cannot run at all, or a start it could not
make, says nothing. The pack's install commands once on the fresh checkout, one start and one test run at most (one more after a set-aside, two when it left data behind), no model call. In container mode both run in a command's own
container, through the start probe's runner and the suite's own sandbox runner.
"""
from __future__ import annotations

import logging
import os
import posixpath
import re
import shlex
import shutil
import stat
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Collection, Sequence

logger = logging.getLogger(__name__)

#: How each gap opens. The README's start line failing as written before the product answers, and the README naming no
#: start line, are known defects (`completion_verdict`, LF.2203); the rest block.
STRANGER_REPLAY_FAILS = "At release the stranger replay fails: "
#: What follows it when the README's start line does not start the product.
README_START_FAILS = "the README start line fails as written: "
#: What follows it when the README names no start line at all.
NO_START_LINE = "the README names no line that starts the product, so a stranger cannot start it"
#: What follows it when the CI file's test command fails.
CI_COMMAND_FAILS = "the CI file's test command fails as written: "
#: What follows it when the product's own install fails on a fresh checkout of what ships.
FRESH_INSTALL_FAILS = "the product's install fails on a fresh checkout of what ships: "
#: How the note opens when the replay's own network stopped the fresh install (a host not resolved, a fetch cut off):
#: not a product failure, so the start is replayed in the workspace and nothing blocks (LF.2394).
INSTALL_NOT_CHECKED = "Not checked whether the product installs on a fresh checkout of what ships: "
#: How the note opens when the CI file's test command was stopped from outside both times it was run: not checked, not
#: failing.
CI_NOT_CHECKED = "Not checked whether the CI file's test command passes as written:"
#: What a start gap adds when the start ran on a fresh checkout, installed by the product's own install commands.
ON_A_FRESH_INSTALL = "on a fresh checkout of what ships, installed by its own install commands"

#: Where the fresh checkout is made, from the workspace root: inside it, where the sandbox runs commands. Removed after.
FRESH_CHECKOUT = ".harness/fresh-checkout"

#: Where the stand-ins for the project's own tools are made, from the workspace root: the first folder on the replayed
#: start's PATH, inside the workspace so a command's own container sees it. Removed after (LF.2406).
STAND_INS = ".harness/stranger-path"
#: How a stand-in's one printed line begins, when the start runs it and no other copy of its tool is on the PATH.
STAND_IN_SAYS = "stranger replay: "
#: What a start gap adds when the start ran a stand-in: the tools it ran by bare name and the project's own copies.
RAN_BY_ITS_BARE_NAME = ("it runs {names} by its bare name, from the PATH: on a stranger's machine that is whatever copy "
                        "comes first on their PATH, or none, never the project's own; the start names the project's "
                        "own copy by its path ({paths})")
#: The most bytes of a file the start lines run that is read for the tools it names.
_MOST_SCRIPT_BYTES = 200_000

#: The most of what the product printed that a gap carries.
MOST_PRINTED = 600
#: Characters of the failing tests named in place of it.
MOST_FAILING = 2_400

Runner = Callable[[Sequence[str], str, str], dict[str, Any]]

_A_FENCE = re.compile(r"^(```|~~~)[ \t]*([\w+-]*)[^\n]*\n(.*?)^\1[ \t]*$", re.M | re.S)
#: The language a fenced block says it is in when it holds lines a shell runs; untagged blocks are read too.
_SHELL_BLOCKS = frozenset({"", "sh", "bash", "shell", "console", "zsh", "terminal", "powershell", "ps1", "cmd"})
_A_PROMPT = re.compile(r"^\s*(?:\$|>|#\s*\$)\s+")
#: A line that sets a variable or changes folder for the line after it.
_SETS_UP = re.compile(r"^(?:export\s+)?[A-Za-z_][A-Za-z0-9_]*=\S*$|^cd\s+\S+$|^set\s+-\w+$")
#: Words a README uses to say a block starts the product.
_SAYS_START = re.compile(r"\b(?:start|starts|starting|run|runs|running|launch|serve|serves|serving)\b", re.I)
#: A line that fetches dependencies, or runs tests: not the start.
_INSTALLS = re.compile(r"\binstall\b|\brestore\b|\bdownload\b", re.I)
_TESTS = re.compile(r"\btests?\b|test\b", re.I)
#: A line that is not a command at all: a request to the product, an answer, a URL.
_NOT_A_COMMAND = re.compile(r"(?:curl|wget|https?:|HTTP/)|^(?:GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\s|^[{}\[\]\"'<]")
#: A container runtime: the sandbox has none, so a line using it is not a start the harness can replay.
_A_CONTAINER_RUNTIME = re.compile(r"^(?:sudo\s+)?(?:docker|podman|nerdctl)\b")
_A_PORT_GIVEN = re.compile(r"\bPORT=(\d+)\b")
_A_PORT_FLAG = re.compile(r"(--port[= ])(\d+)\b")
#: A setting the README leaves for the reader to fill in (`PORT=<port>`, `DATA_DIR=<dir>`, `--port <port>`): a stranger
#: writes a value there, and a shell reads `<port>` as a redirect from a file of that name.
_A_PLACEHOLDER_SETTING = re.compile(r"\b([A-Z][A-Z0-9_]*)=<[^<>\s/]{1,40}>")
_A_PLACEHOLDER_PORT_FLAG = re.compile(r"(--port[= ])<[^<>\s/]{1,40}>")
_A_PLACE_NAME = re.compile(r"(?:DIR|PATH|FILE|FOLDER|ROOT)$")
#: A setting given one absolute path written out (`DATA_DIR=/var/lib/app`, quoted or not), up to where the shell word
#: ends; a list of paths (`/a:/b`, a search path) and a value built from another variable are not one.
_AN_ABSOLUTE_SETTING = re.compile(r"\b([A-Z][A-Z0-9_]*)=(['\"]?)(/[^\s'\"`$;&|<>():\\]*)\2(?=$|[\s;&|)])", re.M)
_A_PARAMETER = re.compile(r"\{[^}/]*\}|:[A-Za-z_]\w*|<[^>/]*>")


def _without_its_comment(line: str) -> str:
    """The line without a trailing shell comment (`node server.js   # serves on http://localhost:3000`).

    A comment starts at a `#` that follows whitespace and sits outside any quotes. Left on, the comment's words are
    read as part of the command: a URL in it made a valid start line "not a command" and the README "named no line
    that starts the product".
    """
    quote = ""
    for at, char in enumerate(line):
        if quote:
            if char == quote:
                quote = ""
        elif char in "'\"":
            quote = char
        elif char == "#" and at > 0 and line[at - 1].isspace():
            return line[:at].rstrip()
    return line


def _the_lines(block: str) -> list[str]:
    lines = []
    for raw in block.splitlines():
        line = _without_its_comment(_A_PROMPT.sub("", raw).strip())
        if line and not line.startswith("#") and not line.startswith("//"):
            lines.append(line)
    return lines


#: A row of a file listing: a bare name (a folder's with its `/`), then a gap of two spaces or a tab, then words that
#: describe it (`start.sh          the single-step start`). A command's own words follow it after one space, and an
#: option, a setting, a redirect or a pipe after a gap is still a command's.
_A_LISTING_ROW = re.compile(r"^(?!\./)([\w.+@-][\w.+@/-]*)(?: {2,}|\t)[ \t]*[A-Za-z`(\"']")
#: The most names of what ships that are gathered to read a README's file listing.
_MOST_NAMES = 20000


def _is_a_listing_row(line: str, names_in_the_tree: Collection[str]) -> bool:
    """Whether a README line is a row of a file listing rather than a command: a bare name of a file or folder the
    product holds (by its name or its path), then two spaces or a tab and words that describe it (LF.2250).

    Measured on one run of a delivered service: its README's layout block, untagged as fences often are, listed
    `start.sh          the single-step start`; the replay took that row for the start line because it names the start
    script, ran it, got `start.sh: not found` (exit 127), and held a product that passed every hidden test. A row
    whose first word starts with `./` or `/`, or is not in the product, is still a command, as is a name followed by an
    option (`start.sh  --port 8080`)."""
    found = _A_LISTING_ROW.match(line.strip())
    if not found:
        return False
    name = found.group(1).rstrip("/")
    return bool(name) and (name in names_in_the_tree or name.rsplit("/", 1)[-1] in names_in_the_tree)


def _names_in_the_tree(folder: str | Path) -> set[str]:
    """The name and the path from `folder` of each file and folder of what ships under it: no tool folder, nothing an
    install put there, nothing of the harness's own. Bounded; empty when it cannot be read."""
    from app.stacks.contract import HARNESS_DIR
    from app.stacks.languages import NOT_THE_PRODUCT

    names: set[str] = set()
    base = Path(folder)
    skipped = {*NOT_THE_PRODUCT, HARNESS_DIR}
    try:
        for here, folders, files in os.walk(base):
            folders[:] = [name for name in folders if name not in skipped]
            for name in [*folders, *files]:
                names.add(name)
                names.add(Path(here, name).relative_to(base).as_posix())
            if len(names) > _MOST_NAMES:
                break
    except OSError:
        logger.debug("Could not list what ships under %s", base, exc_info=True)
    return names


def the_start_lines(readme: str, known_starts: Sequence[str] = (), not_the_start: Sequence[str] = (),
                    listed: Collection[str] = ()) -> list[str]:
    """The README's start line with the lines before it in its block that set it up; [] when it names none.

    The start line is a line of a shell block that is (or holds) one of `known_starts` - the start command the harness
    knows of, `sh start.sh` - else the last line of the first block the README introduces as starting or running the
    product that installs nothing and runs no tests. `not_the_start` are the install and test commands the README may
    show beside it. A request to the product, an answer, a container runtime's line, and a row of a file listing (a
    name of `listed`, the names of what ships, followed by words describing it: LF.2250) are never the start.
    """
    known = [k.strip() for k in known_starts if str(k).strip()]
    excluded = {c.strip() for c in not_the_start if str(c).strip()}

    def startable(line: str) -> bool:
        return (line not in excluded and not _NOT_A_COMMAND.search(line) and not _A_CONTAINER_RUNTIME.match(line)
                and not _SETS_UP.match(line) and not _is_a_listing_row(line, listed))

    blocks = [(match.start(), match.group(3)) for match in _A_FENCE.finditer(readme or "")
              if match.group(2).lower() in _SHELL_BLOCKS]
    for _, block in blocks:
        lines = _the_lines(block)
        # The last such line of the block: one before it that names the start script only prepares it.
        for index in range(len(lines) - 1, -1, -1):
            if startable(lines[index]) and any(k in lines[index] for k in known):
                return _with_its_set_up(lines, index)
    for at, block in blocks:
        introduced = (readme or "")[max(0, at - 300):at]
        if not _SAYS_START.search(introduced.rsplit("```", 1)[-1]):
            continue
        lines = _the_lines(block)
        # The block's last command is its start; a block that ends installing or testing starts nothing.
        last = max((i for i, line in enumerate(lines) if not _SETS_UP.match(line)), default=None)
        if last is not None and startable(lines[last]) and not _INSTALLS.search(lines[last]) \
                and not _TESTS.search(lines[last]):
            return _with_its_set_up(lines, last)
    return []


#: A script by its name: run by a shell when the bit is set, whatever its first line.
_SCRIPT_SUFFIXES = (".sh", ".bash")


def _commands_run_by_their_path(line: str) -> list[tuple[str, str]]:
    """In order, each `("cd", folder)` and each `("run", path)` of a README line: a command named by a relative path
    (`./start.sh`, `scripts/compact.sh`), after any settings before it; [] for a line no shell can split."""
    try:
        lexer = shlex.shlex(line, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        words = list(lexer)
    except ValueError:
        return []
    found: list[tuple[str, str]] = []
    first = True
    for index, word in enumerate(words):
        if word in _BETWEEN_COMMANDS or set(word) <= set("&;|"):
            first = True
            continue
        if not first:
            continue
        if _AN_ASSIGNMENT.match(word):
            continue
        first = False
        if word == "cd" and index + 1 < len(words):
            found.append(("cd", words[index + 1]))
        elif "/" in word and not _NOT_A_PATH.search(word):
            found.append(("run", word))
    return found


def make_runnable_what_the_readme_runs(repo_root: str | Path, project: str = "") -> list[str]:
    """Set the execute bit on each script of what ships that the README's shell blocks run by its path, and say which.

    Measured on one run: the README's start line was `PORT=8080 DATA_DIR=./data ./start.sh`, `start.sh` was on disk as
    mode 644, and the stranger replay got "Permission denied". No stage can set the bit (no role may run `chmod`) and
    the README is right to run it so: the author made it a program (a `#!` line, or a shell script's name). A path
    outside the workspace, or a file that is neither, is left alone. Never raises.
    """
    made: list[str] = []
    try:
        root = Path(repo_root).resolve()
        readme = _the_readme(root, project)
        if readme is None:
            return made
        text = readme.read_text(encoding="utf-8", errors="replace")
        for block in _A_FENCE.finditer(text):
            if block.group(2).lower() not in _SHELL_BLOCKS:
                continue
            here = readme.parent
            for line in _the_lines(block.group(3)):
                for kind, word in _commands_run_by_their_path(line):
                    if kind == "cd":
                        here = here / word
                        continue
                    for place in dict.fromkeys((here, readme.parent)):
                        target = (place / word).resolve()
                        if root not in target.parents or not target.is_file():
                            continue
                        mode = target.stat().st_mode
                        if mode & stat.S_IXUSR:
                            break
                        with target.open("rb") as opened:
                            a_program = opened.read(2) == b"#!" or target.suffix in _SCRIPT_SUFFIXES
                        if a_program:
                            target.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
                            made.append(target.relative_to(root).as_posix())
                        break
    except Exception:  # noqa: BLE001 - a script left as it was is named by the replay, as before
        logger.debug("Could not make the README's scripts runnable", exc_info=True)
    if made:
        logger.info("Made runnable the scripts the README runs by their path: %s", ", ".join(made))
    return made


def _with_its_set_up(lines: list[str], index: int) -> list[str]:
    return [line for line in lines[:index] if _SETS_UP.match(line)] + [lines[index]]


def on_this_port(lines: Sequence[str], port: int) -> str:
    """The start lines as one script, each port the README writes out given as `port`, each place the reader must choose
    (a placeholder, or an absolute path they cannot write) given a temporary folder."""
    script = "\n".join(lines)

    def filled(found: re.Match[str]) -> str:
        name = found.group(1)
        if name.endswith("PORT"):
            return f"{name}={port}"
        if _A_PLACE_NAME.search(name):
            return f'{name}="$(mktemp -d)"'
        return found.group(0)

    script = _A_PLACEHOLDER_SETTING.sub(filled, script)
    script = _AN_ABSOLUTE_SETTING.sub(_a_place_the_reader_can_use, script)
    script = _A_PLACEHOLDER_PORT_FLAG.sub(lambda m: f"{m.group(1)}{port}", script)
    script = _A_PORT_GIVEN.sub(f"PORT={port}", script)
    return _A_PORT_FLAG.sub(lambda m: f"{m.group(1)}{port}", script)


def _a_place_the_reader_can_use(found: re.Match[str]) -> str:
    """A place setting with an absolute path, as a reader who cannot write there would give it (LF.2137).

    Measured: a README started a service with `export DATA_DIR=/var/lib/<name>`; replayed as written by a user who is
    not root, the service exited on "Permission denied" making that folder, and the product was refused. A stranger
    without that system location picks a folder of their own, as for a place left to the reader (`<dir>`). Whether
    the path can be written is decided where the start runs (the replay's own shell, here or in the command's
    container): the path is kept when it exists (the product may only read it) or its nearest existing folder is
    writable, else a fresh temporary folder is given (with the path's own file name in it for a file). A setting that
    is not a place is left as written.
    """
    name, path = found.group(1), found.group(3)
    if not _A_PLACE_NAME.search(name) or path == "/":
        return found.group(0)
    last = path.rstrip("/").rsplit("/", 1)[-1]
    a_file = name.endswith("FILE") or (name.endswith("PATH") and "." in last.lstrip("."))
    fresh = f'd="$(mktemp -d)" && printf "%s/%s" "$d" {shlex.quote(last)}' if a_file else "mktemp -d"
    chosen = (f'p={shlex.quote(path)}; a="$p"; while [ ! -e "$a" ]; do a="$(dirname "$a")"; done; '
              f'if [ "$a" = "$p" ] || [ -w "$a" ]; then printf "%s" "$p"; else {fresh}; fi')
    return f'{name}="$({chosen})"'


def the_route_to_ask(contract_lines: Sequence[Any]) -> tuple[str, bool]:
    """(the path asked once the product starts, whether it must answer with success rather than only answer).

    Its health route when the contract has one (it must answer with success); else the first route it lists with no
    parameter that answers with success (anything short of a server error will do); else `/`. A health line whose every
    stated status is a refusal is the contract saying the product has no health route (`GET /health -> 404`), so it is
    not the route asked: measured on one delivered service, the contract's "no health endpoint exists; `/health` is an
    unknown path and answers 404" made the replay demand success there, and a product that started and answered every
    route of the brief was held as not starting.
    """
    from app.acceptance.interface_contract import without_its_sentence_s_end

    gets = [c for c in contract_lines if getattr(c, "kind", "") == "http" and str(getattr(c, "method", "")) == "GET"
            and str(getattr(c, "path", "")).startswith("/") and not _A_PARAMETER.search(str(getattr(c, "path", "")))]
    # A lock kept before the contract's reading took a sentence's full stop off its route still holds `/health.`.
    for check in gets:
        if "health" in str(check.path).lower() and not _only_refusals(check):
            return without_its_sentence_s_end(str(check.path)), True
    for check in gets:
        if not getattr(check, "role", "") and not getattr(check, "made_through", "") \
                and 0 < int(getattr(check, "status", 0) or 0) < 400:
            return without_its_sentence_s_end(str(check.path)), False
    return "/", False


def _only_refusals(check: Any) -> bool:
    """True when every status a contract line states is 400 or above; a line that states none is not one."""
    stated = [int(s or 0) for s in (getattr(check, "statuses", None) or [getattr(check, "status", 0)])
              if str(s or 0).isdigit() and int(s or 0) > 0]
    return bool(stated) and all(s >= 400 for s in stated)


#: How a status the start probe reports reads: `GET /x` answered 200.
_ANSWERED = re.compile(r"answered (\d{3})\b")


def answered_well(status: str, strict: bool) -> bool:
    """Whether the start probe's `status` says the route answered: with success when `strict`, short of 500 else."""
    found = _ANSWERED.search(status or "")
    if not found:
        return False
    code = int(found.group(1))
    return code < 400 if strict else code < 500


_A_RUN_STEP = re.compile(r"^(\s*)(?:-\s+)?run:\s*(.*)$")
_A_WORKING_DIRECTORY = re.compile(r"^\s*working-directory:\s*(.+?)\s*$", re.M)


def _scalar(text: str) -> str:
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        if text[0] == '"':
            import json

            try:
                return str(json.loads(text))
            except ValueError:
                return text[1:-1]
        return text[1:-1].replace("''", "'")
    return text


def ci_steps(workflow: str) -> tuple[str, list[str]]:
    """(the workflow's working directory, "" when it names none; each `run:` step's command, in order)."""
    folder = _A_WORKING_DIRECTORY.search(workflow or "")
    steps: list[str] = []
    lines = (workflow or "").splitlines()
    index = 0
    while index < len(lines):
        found = _A_RUN_STEP.match(lines[index])
        index += 1
        if not found:
            continue
        value = found.group(2).strip()
        if value in ("|", ">", "|-", ">-", "|+", ">+"):
            body: list[str] = []
            indent = None
            while index < len(lines) and (not lines[index].strip()
                                          or len(lines[index]) - len(lines[index].lstrip()) > len(found.group(1))):
                if lines[index].strip():
                    indent = indent if indent is not None else len(lines[index]) - len(lines[index].lstrip())
                    body.append(lines[index][indent:])
                index += 1
            value = "\n".join(body).strip()
        else:
            value = _scalar(value)
        if value:
            steps.append(value)
    return (_scalar(folder.group(1)) if folder else ""), steps


def the_test_steps(steps: Sequence[str], unit_commands: Sequence[str], not_run: Sequence[str] = ()) -> list[str]:
    """The CI steps to replay: those that are a unit test command; else, in a CI file the product wrote, each that
    names a test. `not_run` (the acceptance suite's command, the install commands) is never one of them."""
    skipped = {c.strip() for c in not_run if c.strip()}
    units = {c.strip() for c in unit_commands if c.strip()}
    chosen = [step for step in steps if step.strip() in units]
    if chosen:
        return chosen
    return [step for step in steps if step.strip() not in skipped and _TESTS.search(step) and not _INSTALLS.search(step)]


#: An option whose value is what the run leaves out, so the folder it names is not what runs.
_LEAVES_OUT = re.compile(r"^--?(?:ignore|exclude|deselect|skip)[\w-]*", re.I)


def runs_the_locked_suite(step: str, folder: str, suite_folder: str, unit_folders: Sequence[str],
                          command: str = "") -> bool:
    """Whether a CI step runs the locked acceptance suite, whatever flags it was written with: it names the suite's
    folder, or a path in it, and no unit test folder, or it is the suite's `command` with other options.

    The release has just run that suite. Measured on a delivered part: its CI file ran the suite with a report option
    of its own, one page test timed out in that second run, and a product that had passed 82 of 82 was not deliverable.
    `folder` is where the step runs, each folder from the workspace's root.
    """
    try:
        words = shlex.split(step)
        ours = [word for word in shlex.split(command) if not word.startswith("-")]
    except ValueError:
        return False
    named = [word for before, word in zip(["", *words], words)
             if not word.startswith("-") and not _LEAVES_OUT.match(before)]
    if ours and named == ours:
        return True

    def inside(path: str, parent: str) -> bool:
        return bool(parent) and PurePosixPath(path).is_relative_to(PurePosixPath(parent))

    places = [posixpath.normpath(posixpath.join(folder or ".", word)) for word in named]
    if any(inside(place, unit) for place in places for unit in unit_folders):
        return False
    return any(inside(place, suite_folder) for place in places) or inside(posixpath.normpath(folder or "."), suite_folder)


def _gap(what: str) -> str:
    return STRANGER_REPLAY_FAILS + what


def _printed(output: str) -> str:
    from app.stacks.scaffold import where_it_failed
    from app.tools.untrusted_text import defanged

    return defanged(where_it_failed(str(output or ""), MOST_PRINTED), MOST_PRINTED).strip() or "(nothing)"


def _what_failed(root: Path, unit_step: bool, output: str) -> str:
    """The failing tests the pack's own report names, each with its assertion; what was printed when it names none."""
    from app import ci
    from app.tools.untrusted_text import defanged

    named = ci.each_failing_unit_test(ci.unit_failure_messages_in_the_pack_s_report(root)) if unit_step else ""
    return f"these tests fail:\n{defanged(named, MOST_FAILING)}" if named else _printed(output)


def _the_readme(root: Path, project: str) -> Path | None:
    from app.stacks.release_docs import README_NAMES

    for base in ([root / project] if project else []) + [root]:
        for name in README_NAMES:
            if (base / name).is_file():
                return base / name
    return None


def _is_started(root: Path, pack: Any, record: dict[str, Any] | None = None) -> bool:
    """Whether the product is one that is started (a service or a page), not a tool or a library one runs or imports.

    By the pack's kind or the run's own (`start_output.has_nothing_to_start`)."""
    from app.acceptance import start_output
    from app.acceptance.interface_contract import the_locked_contract

    if pack is not None:
        return not start_output.has_nothing_to_start((pack, record or {}))
    return start_output.command_for(root) is not None or any(c.kind == "http" for c in the_locked_contract(root))


def _checked_out(root: Path, source: Path, target: Path) -> bool:
    """Copy into `target` what ships of `source`: the files git tracks there, else every file but what an install, a
    build or the harness put there. Whether anything was copied."""
    from app.stacks.contract import HARNESS_DIR
    from app.stacks.languages import GENERATED_BESIDE, NOT_THE_PRODUCT, is_generated
    from app.tools.version_control import shipped_files

    folder = source.relative_to(root).as_posix() if source != root else ""
    listed = shipped_files(root, folder)
    if listed is not None:
        relative = [Path(name).relative_to(folder) if folder else Path(name) for name in listed]
    else:
        relative = []
        skipped = {*NOT_THE_PRODUCT, HARNESS_DIR}
        for here, folders, files in os.walk(source):
            folders[:] = [name for name in folders if name not in skipped
                          and not (name in GENERATED_BESIDE and is_generated(name, files))]
            relative += [Path(here, name).relative_to(source) for name in files]
    copied = 0
    for name in relative:
        if name.parts and name.parts[0] == HARNESS_DIR:
            continue
        origin = source / name
        if not origin.is_file():
            continue
        destination = target / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origin, destination)
        copied += 1
    return copied > 0


#: Where a shell command ends and the next begins, in a line of the README's start block.
_BETWEEN_COMMANDS = frozenset({"&&", ";", "||", "&", "|"})


#: A word no folder can be named by: an option, a variable, a home folder, a pattern, a URL or `host:port`, a setting.
_NOT_A_PATH = re.compile(r"^[-/~]|[$`=*?\[\]{}<>:]")
#: A setting before a command's name (`PORT=8000 ./start.sh`).
_AN_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")


def _what_the_start_reads(lines: Sequence[str]) -> list[tuple[str, str]] | None:
    """In order, each folder the start lines `cd` into (`("cd", X)`: a separate `cd X` line, or a `cd X && ...` leading
    a command) and each relative path a command of theirs names (`("path", X)`: a word with a `/` in it, the command's
    own name too, such as `./start.sh`, `<project>/start.sh` or `bash <project>/start.sh`; never a setting, an option,
    a redirect's file, an absolute path or a word built from a variable). None when a `cd` is not to a plain relative
    folder (absolute, a variable, `~`, `-`): no start place changes where it lands (LF.2146, LF.2149)."""
    steps: list[tuple[str, str]] = []
    for line in lines:
        try:
            lexer = shlex.shlex(line, posix=True, punctuation_chars=True)
            lexer.whitespace_split = True
            words = list(lexer)
        except ValueError:
            return None
        first, skip = True, False
        for index, word in enumerate(words):
            if word in _BETWEEN_COMMANDS or set(word) <= set("&;|"):
                first, skip = True, False
                continue
            if skip:
                skip = False
                continue
            if set(word) <= set("<>&") and set(word) & set("<>"):
                skip = True  # a redirect: the word after it is a file the command writes or reads, not where it runs
                continue
            if first and _AN_ASSIGNMENT.match(word):
                continue
            if first and word == "cd":
                folder = words[index + 1] if index + 1 < len(words) else ""
                if not folder or folder in _BETWEEN_COMMANDS or folder.startswith(("/", "~", "-")) or "$" in folder:
                    return None
                steps.append(("cd", folder))
                first, skip = False, True
                continue
            if "/" in word and not _NOT_A_PATH.search(word) and word.strip("/."):
                steps.append(("path", word))
            first = False
    return steps


def _what_it_reaches(start: Path, steps: Sequence[tuple[str, str]]) -> tuple[Path, dict[int, Path]] | None:
    """(where the `cd`s of the start lines take a shell that starts in `start`; each path they name that is there, by
    its place among `steps`); None when a `cd` names no folder there."""
    here = start
    found: dict[int, Path] = {}
    for index, (kind, word) in enumerate(steps):
        named = Path(os.path.normpath(here / word))
        if kind == "cd":
            if not named.is_dir():
                return None
            here = named
        elif named.exists():
            found[index] = named
    return here, found


def _the_start_place(root: Path, readme_folder: Path, steps: Sequence[tuple[str, str]],
                     first: Path | None = None) -> Path:
    """Where a stranger runs the README's start lines: of `first` (the project's folder for lines with no `cd`, else the
    README's own folder), the README's own folder and each folder above it up to the root of what ships (the
    repository a stranger clones), the first where every `cd` resolves and every path the lines name that is found
    from any of them is found (LF.2146, LF.2149). When none has them all, the first where the `cd`s resolve; else
    `first`, where the start then fails as written. A path found from none of them (a file the product writes, a wrong
    name) decides nothing.

    Measured on two runs of a delivered service, its README in the project's folder: one said
    `cd <project> && ... ./start.sh`, the other `bash <project>/start.sh` - each right for a stranger who clones the
    repository and reads the README from its root. Replayed from the README's own folder, `cd` found no such folder,
    then `bash` no such file, and a product that passed every hidden test was refused.
    """
    first = first or readme_folder
    places = [first]
    here = readme_folder
    while True:
        if here not in places:
            places.append(here)
        if here == root or root not in here.parents:
            break
        here = here.parent
    reached = {place: _what_it_reaches(place, steps) for place in places}
    resolved = [place for place in places if reached[place] is not None]
    found_somewhere = {index for place in resolved for index in reached[place][1]}
    for place in resolved:
        if found_somewhere <= reached[place][1].keys():
            return place
    return resolved[0] if resolved else first


def _a_fresh_install(root: Path, project: str, pack: Any, record: dict[str, Any], runner: Runner | None,
                     source: Path) -> tuple[Path | None, str]:
    """(a fresh checkout of what ships of `source`, installed by the pack's own install commands; a gap when an install
    exits non-zero on it). (None, "") when there is no install to run, or the sandbox did not run one, and (None, a note
    opening with `INSTALL_NOT_CHECKED`) when the replay's own network stopped it: the start is then replayed in the
    workspace, as before. The checkout keeps the project's place under the root of
    what ships (`<checkout>/<project>`), so a start line that changes into the project's folder from that root resolves
    there as in a stranger's clone."""
    from app.acceptance import unmeasured
    from app.stacks.scaffold import _exit_code

    install = [list(argv) for argv in pack.commands(project, record.get("package"))["install"]] if pack else []
    if not install:
        return None, ""
    shutil.rmtree(root / FRESH_CHECKOUT, ignore_errors=True)
    target = root / FRESH_CHECKOUT / (source.relative_to(root) if source != root else "product")
    if not _checked_out(root, source, target):
        return None, ""
    if runner is None:
        from app.stacks.scaffold import sandbox_runner

        runner = sandbox_runner(root)
    where = target.relative_to(root).as_posix()
    for argv in install:
        outcome = runner(argv, "install", where) or {}
        stopped = ""
        if "returncode" in outcome:
            stopped = unmeasured.why(outcome) or (unmeasured.a_fetch_cut_off(outcome) if _exit_code(outcome) else "")
        if "returncode" not in outcome or stopped:
            logger.info("The fresh install could not be made (%s): the start is replayed in the workspace",
                        str(outcome.get("error") or stopped)[:200])
            shutil.rmtree(root / FRESH_CHECKOUT, ignore_errors=True)
            # The network the replay runs with, not the product: said as not checked, never a gap that blocks.
            return None, (f"{INSTALL_NOT_CHECKED}`{shlex.join(argv)[:200]}` was stopped by the replay's own network "
                          f"({stopped}); the start was replayed in the workspace instead." if stopped else "")
        code = _exit_code(outcome)
        if code != 0:
            said = "\n".join(str(outcome.get(k) or "") for k in ("stdout", "stderr"))
            return target, _gap(f"{FRESH_INSTALL_FAILS}`{shlex.join(argv)[:200]}` exited {code}: {_printed(said)}")
    return target, ""


def the_project_s_own_tool_folders(places: Sequence[Path]) -> list[Path]:
    """The folders of programs the project's own installs made, in each of `places`: the `bin` and `.bin` folder of
    each folder a package manager or interpreter fills (`languages.INSTALLED`: `.venv/bin`, `node_modules/.bin`).
    Never raises."""
    from app.stacks.languages import INSTALLED

    found: list[Path] = []
    for place in dict.fromkeys(places):
        for name in sorted(INSTALLED):
            for programs in (Path(place) / name / "bin", Path(place) / name / ".bin"):
                try:
                    if programs.is_dir() and programs not in found:
                        found.append(programs)
                except OSError:
                    continue
    return found


def _the_text_the_start_runs(lines: Sequence[str], where: Path, root: Path) -> str:
    """The start lines and the text of each script of what ships they run (a word naming a file from `where`, such as
    `start.sh`), and of each script those run in turn, two levels at most."""
    texts = ["\n".join(lines)]
    seen: set[Path] = set()
    frontier = list(texts)
    for _ in range(2):
        named: list[str] = []
        for text in frontier:
            named += re.findall(r"[\w./-]+", text)
        frontier = []
        for word in dict.fromkeys(named):
            try:
                target = (where / word).resolve()
                if target in seen or not (target == root or root.resolve() in target.parents) or not target.is_file() \
                        or target.stat().st_size > _MOST_SCRIPT_BYTES:
                    continue
                seen.add(target)
                text = target.read_text(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                continue
            if "\x00" not in text:
                texts.append(text)
                frontier.append(text)
    return "\n".join(texts)


def the_tools_it_names_bare(text: str, folders: Sequence[Path]) -> dict[str, Path]:
    """Each program of the project's own tool `folders` that `text` names by its bare name (`exec gunicorn`, `command
    -v vite`), never by a path (`.venv/bin/gunicorn`), with the folder its first copy is in."""
    named: dict[str, Path] = {}
    for folder in folders:
        try:
            programs = sorted(entry.name for entry in folder.iterdir()
                              if not entry.name.startswith(".") and (entry.is_symlink() or entry.is_file()))
        except OSError:
            continue
        for name in programs:
            if name not in named and re.search(rf"(?<![\w./-]){re.escape(name)}(?![\w./-])", text):
                named[name] = folder
    return named


def _a_stand_in(name: str, folder: str) -> str:
    """A shell program named `name` that runs the next copy of `name` on the PATH after its own folder, or, with none,
    says the start ran the project's tool by its bare name and exits 127, as a missing command does."""
    said = (f"{STAND_IN_SAYS}`{name}` was run by its bare name from the PATH. A stranger's machine has another "
            f"`{name}` there, or none, not the project's own in `{folder}`: the start names that copy by its path.")
    return ("#!/bin/sh\n"
            "# The stranger replay's stand-in for a tool the start runs by its bare name (LF.2406).\n"
            'own="${0%/*}"\n'
            "IFS=:\n"
            "for place in $PATH; do\n"
            '  if [ -n "$place" ] && [ "$place" != "$own" ] && [ -f "$place"/' + shlex.quote(name)
            + ' ] && [ -x "$place"/' + shlex.quote(name) + " ]; then\n"
            "    unset IFS\n"
            '    exec "$place"/' + shlex.quote(name) + ' "$@"\n'
            "  fi\n"
            "done\n"
            f"echo {shlex.quote(said)} >&2\n"
            "exit 127\n")


def make_the_stand_ins(root: Path, tools: dict[str, Path]) -> Path | None:
    """Write a stand-in (`_a_stand_in`) for each of `tools` into the workspace's `STAND_INS` folder; the folder, or None
    when there is none to write."""
    if not tools:
        return None
    folder = root / STAND_INS
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True, exist_ok=True)
    for name, home in tools.items():
        try:
            shown = home.relative_to(root).as_posix()
        except ValueError:
            shown = home.as_posix()
        stand_in = folder / name
        stand_in.write_text(_a_stand_in(name, shown.split(FRESH_CHECKOUT + "/", 1)[-1]))
        stand_in.chmod(0o755)
    return folder


def a_path_without_the_project_s_folders(path: str, root: Path) -> str:
    """`path` without any folder in the workspace (the project's virtualenv, a tool folder of its installs) and without
    any interpreter environment's own programs (a folder beside a `pyvenv.cfg`, the harness's own among them): what a
    stranger's PATH has that the run's does not."""
    kept: list[str] = []
    workspace = os.path.realpath(root)
    for entry in str(path or "").split(os.pathsep):
        if not entry:
            continue
        real = os.path.realpath(entry)
        if real == workspace or real.startswith(workspace + os.sep):
            continue
        if os.path.isfile(os.path.join(os.path.dirname(real), "pyvenv.cfg")):
            continue
        if entry not in kept:
            kept.append(entry)
    return os.pathsep.join(kept)


def _what_the_stand_ins_said(output: str, tools: dict[str, Path], root: Path) -> str:
    """`RAN_BY_ITS_BARE_NAME` for the stand-ins whose words are in `output`; "" when none ran."""
    ran = [name for name in tools if f"{STAND_IN_SAYS}`{name}`" in str(output or "")]
    if not ran:
        return ""

    def own(name: str) -> str:
        try:
            shown = (tools[name] / name).relative_to(root).as_posix()
        except ValueError:
            shown = (tools[name] / name).as_posix()
        return f"`{shown.split(FRESH_CHECKOUT + '/', 1)[-1]}`"

    return RAN_BY_ITS_BARE_NAME.format(names=", ".join(f"`{name}`" for name in ran),
                                       paths=", ".join(own(name) for name in ran))


def _the_start(root: Path, project: str, pack: Any, record: dict[str, Any], runner: Runner | None = None) -> str:
    """A gap when the README's start does not start the product; "" when it does or could not be tried. The fresh
    checkout it is started in, and the stand-ins put on its PATH, are removed afterwards, whatever happened."""
    try:
        return _the_start_in(root, project, pack, record, runner)
    finally:
        shutil.rmtree(root / FRESH_CHECKOUT, ignore_errors=True)
        shutil.rmtree(root / STAND_INS, ignore_errors=True)


def _the_start_in(root: Path, project: str, pack: Any, record: dict[str, Any], runner: Runner | None) -> str:
    from app.acceptance import start_output, start_probe
    from app.acceptance.interface_contract import the_locked_contract
    from app.stacks import release_docs
    from app.tools.sandbox import product_code_runs_in_its_own_container, product_environment, timeout_for

    readme = _the_readme(root, project)
    if readme is None:
        return _gap(NO_START_LINE + " (it has no README).")
    known = ["start.sh"]
    started = start_output.command_for(root)
    if started:
        known.insert(0, shlex.join(started[0]))
    known += release_docs._the_pack_s_start(pack) if pack is not None else []  # noqa: SLF001 - the README's own list
    others: list[str] = []
    if pack is not None:
        commands = pack.commands(project, record.get("package"))
        others += [shlex.join(argv) for argv in commands["install"]]
        others += [shlex.join(commands["unit_test"]), shlex.join(commands["acceptance_test"])]
    lines = the_start_lines(readme.read_text(encoding="utf-8", errors="replace"), known, others,
                            _names_in_the_tree(readme.parent))
    if not lines:
        return _gap(NO_START_LINE + ".")
    port = start_probe._free_port()  # noqa: SLF001 - the probe's own
    script = on_this_port(lines, port)
    route, strict = the_route_to_ask(the_locked_contract(root))
    # Where the README is read from: the project's folder for lines with no `cd`, else the README's own; else, where its
    # `cd`s and the paths it names are not found there, the nearest folder above it, up to the root of what ships,
    # where they are (LF.2146, LF.2149). A `cd` no place changes runs from the README's own folder.
    source = root / project if project else root
    steps = _what_the_start_reads(lines)
    changes_folder = any(kind == "cd" for kind, _ in steps or [])
    if steps is None:
        where = readme.parent
    else:
        where = _the_start_place(root, readme.parent, steps, readme.parent if changes_folder else source)
    # On a fresh checkout of what ships, installed by its own install commands, where the start runs in the project's
    # folder (LF.2075): what a stranger's install resolves today, not what the run installed hours before. A start
    # place above the project from which the lines land in it (`cd <project>`), or name only what is in it
    # (`bash <project>/start.sh`), runs from the same place above the checkout's project folder.
    reached = _what_it_reaches(where, steps) if steps else None

    def _in_the_project(path: Path) -> bool:
        return path == source or source in path.parents

    above = bool(project) and where in source.parents and (where == root or root in where.parents) \
        and reached is not None and all(_in_the_project(path) for path in reached[1].values()) \
        and (_in_the_project(reached[0]) if changes_folder else bool(reached[1]))
    fresh, not_checked = None, ""
    if where == source or source in where.parents or above:
        fresh, failed = _a_fresh_install(root, project, pack, record, runner, source)
        if failed.startswith(INSTALL_NOT_CHECKED):
            not_checked = failed
        elif failed:
            return failed
        if fresh is not None:
            where = fresh / where.relative_to(source) if not above \
                else root / FRESH_CHECKOUT / where.relative_to(root)
    wait = max(5.0, float(timeout_for("start", root)) - 5.0)
    # As a stranger's machine runs it (LF.2406): no folder of the project's own installs ahead on the PATH, and each
    # tool of theirs that the start names by its bare name first found as a stand-in, which runs the next copy on the
    # PATH and, with none, says so. Measured on a delivered service: its start file ran `command -v gunicorn && exec
    # gunicorn`; here the project's virtualenv led the PATH and the replay passed, and the scorer's PATH led to
    # another environment's copy, without the product's framework, so not one hidden test could reach it.
    tools = the_tools_it_names_bare(_the_text_the_start_runs(lines, where, root),
                                    the_project_s_own_tool_folders([where, *([fresh] if fresh else []), source, root]))
    stand_ins = make_the_stand_ins(root, tools)
    if product_code_runs_in_its_own_container():
        # The image's own PATH, with only the stand-ins in front of it: a caller's PATH takes the project's
        # virtualenv off the front (`sandbox._container_environment`).
        status, output = start_probe._probe_in_its_container(  # noqa: SLF001 - the start probe's runner
            root, where, {"PORT": str(port), "PATH": str(stand_ins or "")}, route, command=script, wait=wait,
            printed=True)
        if not status:
            return not_checked
    else:
        env = product_environment(str(root), {"PORT": str(port)})
        env["PATH"] = os.pathsep.join(part for part in (str(stand_ins or ""),
                                                        a_path_without_the_project_s_folders(env["PATH"], root)) if part)
        status, output = start_probe._probe_here(  # noqa: SLF001
            where, env, route, command=script, wait=wait, printed=True)
    if answered_well(status, strict):
        return not_checked
    shown = " && ".join(lines)
    bare = _what_the_stand_ins_said(output, tools, root)
    return _gap(f"{README_START_FAILS}`{shown[:300]}` (only `PORT` set{', ' + ON_A_FRESH_INSTALL if fresh else ''}) - "
                f"{status}{'; ' + bare if bare else ''}. It printed: {_printed(output)}")


def _the_ci_run(root: Path, project: str, pack: Any, record: dict[str, Any], runner: Runner | None) -> str:
    """A gap when the CI file's test command fails as written; "" when it passes, or there is none to run."""
    from app import ci
    from app.acceptance import unmeasured
    from app.stacks.scaffold import _exit_code

    files = sorted({*root.glob(".github/workflows/*.y*ml"), *((root / project).glob(".github/workflows/*.y*ml")
                                                               if project else [])})
    if not files:
        return ""
    units: list[str] = []
    not_run: list[str] = []
    unit_argv: list[str] = []
    from app.acceptance import suite

    where = suite.location(root)
    suite_folder = posixpath.join(where[0], where[1]) if where and suite.is_locked(root) else ""
    unit_folders = [posixpath.join(project, pack.unit_dir)] if pack is not None and pack.unit_dir else []
    acceptance = ""
    if pack is not None:
        commands = pack.commands(project, record.get("package"))
        unit_argv = [str(part) for part in (record.get("unit_test") or commands["unit_test"])]
        units = [shlex.join(commands["unit_test"]), shlex.join(unit_argv)]
        acceptance = shlex.join(commands["acceptance_test"]) if suite_folder else ""
        not_run = [shlex.join(commands["acceptance_test"]), *(shlex.join(argv) for argv in commands["install"])]
    for workflow in files:
        folder, steps = ci_steps(workflow.read_text(encoding="utf-8", errors="replace"))
        if project and workflow.is_relative_to(root / project):
            # A workflow in the project's own folder runs from there.
            folder = (Path(project) / folder).as_posix() if folder else project
        for step in the_test_steps(steps, units, not_run):
            if step.strip() not in units and runs_the_locked_suite(step, folder, suite_folder, unit_folders, acceptance):
                logger.info("The CI step runs the locked suite, which the release has just run: %s", step[:200])
                continue
            try:
                argv = shlex.split(step)
            except ValueError:
                continue
            if not argv or "\n" in step or any(part in ("&&", "||", "|", ";", ">", "<") for part in argv):
                # A shell line: the sandbox runs programs, not shells, so the harness cannot replay it word for word.
                logger.info("The stranger replay cannot run a CI step that needs a shell: %s", step[:200])
                continue
            # The pack's own unit step writes the pack's report, which names each test it ran.
            unit_step = pack is not None and step.strip() in units
            if runner is None:
                from app.stacks.scaffold import sandbox_runner

                runner = sandbox_runner(root)
            kept = ci.the_unit_run_kept(root, argv) if argv == unit_argv else None
            if kept is not None:
                if kept.get("passed"):
                    continue
                if unit_step and _passes_once_set_aside(root, project, argv, folder, runner, kept.get("unit")):
                    continue
                return _gap(f"{CI_COMMAND_FAILS}`{step[:200]}` failed on the unchanged product: "
                            f"{_what_failed(root, unit_step, str(kept.get('output') or ''))}")
            if unit_step:
                from app.acceptance import junit

                junit.clear(root / project / pack.unit_report)
            outcome = runner(argv, "test", folder) or {}
            if unit_step and _failed_without_a_report(root, outcome):
                # A run that says nothing of any test is measured once more, and one stopped both times is not checked.
                outcome = runner(argv, "test", folder) or {}
                stopped = _failed_without_a_report(root, outcome) and unmeasured.stopped_from_outside(outcome)
                if stopped:
                    return f"{CI_NOT_CHECKED} `{step[:200]}`: {stopped}, twice."
            if "returncode" not in outcome:
                logger.info("The stranger replay could not run the CI step %s: %s", step[:200],
                            str(outcome.get("error") or "")[:200])
                continue
            code = _exit_code(outcome)
            if code != 0:
                read = ci.unit_outcomes_in_the_pack_s_report(root) if unit_step else None
                if read and read[1] and _passes_once_set_aside(root, project, argv, folder, runner, read[0]):
                    continue
                said = "\n".join(str(outcome.get(k) or "") for k in ("stdout", "stderr"))
                return _gap(f"{CI_COMMAND_FAILS}`{step[:200]}` exited {code}: {_what_failed(root, unit_step, said)}")
    return ""


def _failed_without_a_report(root: Path, outcome: dict[str, Any]) -> bool:
    """Whether the pack's unit step ended with a failing code of its own and wrote no report."""
    from app import ci
    from app.stacks.scaffold import _exit_code

    if "returncode" not in outcome or outcome.get("error") or _exit_code(outcome) == 0:
        return False
    read = ci.unit_outcomes_in_the_pack_s_report(root)
    return read is not None and not read[1]


def _the_locked_suite_passed_in_full(root: Path) -> bool:
    from app.acceptance import suite

    last = suite.last_result(root)
    return (suite.is_locked(root) and bool(last.get("ran")) and int(last.get("failed") or 0) == 0
            and int(last.get("passed") or 0) > 0)


def _passes_once_set_aside(root: Path, project: str, argv: list[str], folder: str, runner: Runner,
                           outcomes: Any) -> bool:
    """Whether the CI file's unit step passes once the unit tests failing in it are set aside, beside a locked suite
    that passed in full (`unit_test_quarantine.set_aside_failing_at_release`): the same tests the run sets aside are
    the ones a stranger's CI run leaves out, and the release names them. The step runs once more, at most."""
    from app import ci
    from app.graph import unit_test_quarantine
    from app.stacks.scaffold import _exit_code

    if not isinstance(outcomes, dict) or not outcomes or not unit_test_quarantine.enabled() \
            or not _the_locked_suite_passed_in_full(root):
        return False

    left: dict[str, Any] = {}

    def ran() -> bool:
        outcome = runner(argv, "test", folder) or {}
        return "returncode" in outcome and _exit_code(outcome) == 0

    def run_again() -> bool:
        if ran():
            return True
        # The step's first run may have written data a stranger's fresh checkout does not have: tests that keep their
        # records in the product's own data folder. Measured on a service run: 13 tests failed on the accounts the
        # first run left, none of them failing at first. Once the data only this run wrote is gone (the release's own
        # rule, `remove_the_run_s_own_data`), the step runs once more; what failed on it is said, never dropped.
        failed_on_it = ci.unit_failure_messages_in_the_pack_s_report(root)
        emptied = _the_data_the_run_wrote(root, project)
        if not emptied or not ran():
            return False
        left.update(folders=emptied, failed=failed_on_it)
        return True

    aside = unit_test_quarantine.set_aside_failing_at_release(
        root, {str(k): str(v) for k, v in outcomes.items()}, ci.unit_failure_messages_in_the_pack_s_report(root),
        run_again, project)
    if aside is None:
        # What the run set aside but left in its file, the step still runs and fails on: not claimed set aside.
        unit_test_quarantine.not_set_aside_after_all(root, [str(k) for k, v in outcomes.items() if v == "failed"])
    else:
        if left:
            unit_test_quarantine.record_the_data_left_behind(root, left["folders"], left["failed"])
        # What the run set aside but left in its file, neither moved nor marked, the step that now passes ran and
        # passed: it is not set aside (measured: 13 such tests failed in the run only on data earlier runs left).
        unit_test_quarantine.not_set_aside_after_all(root, list(unit_test_quarantine.set_aside(root)))
    return aside is not None


def _the_data_the_run_wrote(root: Path, project: str) -> list[str]:
    """Remove the data only this run's tests wrote (`release_audits.remove_the_run_s_own_data`, from the run's start);
    the folders and files removed, [] when none or the run's start is not known."""
    from app.stacks import release_audits
    from app.tools.repository import PROJECT_MARKER

    try:
        marker = root / PROJECT_MARKER
        if not marker.is_file():
            return []
        return release_audits.remove_the_run_s_own_data(root, project, marker.stat().st_mtime)
    except OSError:
        logger.debug("Could not remove the data the run's tests wrote", exc_info=True)
        return []


def what_a_stranger_finds(repo_root: str | Path, *, runner: Runner | None = None) -> list[str]:
    """A blocking gap for the README's start and one for the CI file's test command when either fails; [] when both
    pass or neither could be tried. Never raises."""
    gaps: list[str] = []
    try:
        from app.acceptance import suite
        from app.stacks import contract

        root = Path(repo_root)
        found = contract.the_pack(root)
        pack, record = found if found else (None, contract.read(root) or {})
        where = suite.location(root)
        project = str((record or {}).get("project") or (where[0] if where else "") or "")
        record = record or {}
    except Exception:  # noqa: BLE001 - a replay that cannot begin says nothing
        logger.debug("Could not begin the stranger replay", exc_info=True)
        return gaps
    try:
        if _is_started(root, pack, record):
            started = _the_start(root, project, pack, record, runner)
            if started:
                gaps.append(started)
    except Exception:  # noqa: BLE001
        logger.debug("Could not replay the README's start", exc_info=True)
    try:
        ran = _the_ci_run(root, project, pack, record, runner)
        if ran:
            gaps.append(ran)
    except Exception:  # noqa: BLE001
        logger.debug("Could not replay the CI file's test command", exc_info=True)
    # The replay runs after the release cleared the run's own data, and a start with no `DATA_DIR` keeps its data in the
    # product's own `data` folder (the kept start file's default, LF.2062): what the replay wrote does not ship either.
    emptied = _the_data_the_run_wrote(root, project)
    if emptied:
        logger.info("Left out of the release the data the stranger replay wrote: %s", ", ".join(emptied))
    if gaps:
        logger.warning("At release the stranger replay fails: %d gap(s)", len(gaps))
    return gaps


__all__ = ["CI_COMMAND_FAILS", "CI_NOT_CHECKED", "FRESH_CHECKOUT", "FRESH_INSTALL_FAILS", "INSTALL_NOT_CHECKED", "NO_START_LINE",
           "ON_A_FRESH_INSTALL",
           "README_START_FAILS", "STRANGER_REPLAY_FAILS", "answered_well",
           "ci_steps", "on_this_port", "the_route_to_ask", "the_start_lines", "the_test_steps", "what_a_stranger_finds"]
