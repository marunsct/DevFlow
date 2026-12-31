"""Tell a stage what is in the workspace before it starts looking.

Every stage begins the same way: `ls /`, `ls /project`, then a read of each
file it might care about. It has to, because an agent is built per stage and
none of them can see what an earlier one learned.

Measured on one run: 257 `read_file` calls over 22 distinct files, and the
opening moves of `technical_lead`, `test_round_0`, `milestone_review`,
`security_review` and every specialist are near-identical - list the root, list
the project, read `app.js`, read `index.html`, read the tests. Each of those is
a model turn carrying the whole conversation, and the answer was the same every
time.

A digest does not replace reading a file. It replaces *finding out what there
is to read*, which is the part that was rediscovered twenty-five times. An
agent that knows `app.js` is 229 lines and exports `createTask`, `toggleTask`
and `renderTasks` can go straight to the one it needs.

Injected into the model request and never written to state: it is context
the model needs on each call, not a message that should accumulate.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.agents import notes_in_place
from app.switches import declare_switch

logger = logging.getLogger(__name__)

#: Beyond this the digest costs more context than the calls it saves.
MAX_FILES = 40

#: Retained for the tests that pin the old behaviour's boundary. The digest is
#: now injected on every call: `override` does not persist it, so "repeating
#: it" costs one copy per request and accumulates nothing, while injecting it
#: once left the agent with no map from the second call onwards.
FIRST_CALL_MESSAGES = 2

_SYMBOL_PATTERNS = (
    re.compile(r"^\s*(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_$][\w$]*)", re.M),
    re.compile(r"^\s*(?:export\s+)?(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?\(", re.M),
    re.compile(r"^\s*(?:export\s+)?class\s+([A-Za-z_$][\w$]*)", re.M),
    re.compile(r"^\s*def\s+([A-Za-z_][\w]*)", re.M),
    re.compile(r"^\s*class\s+([A-Za-z_][\w]*)", re.M),
)

_CODE_SUFFIXES = {".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".py"}


def _symbols(text: str, limit: int = 8) -> list[str]:
    """Top-level names a reader would look for, in source order."""
    found: list[str] = []
    for pattern in _SYMBOL_PATTERNS:
        for match in pattern.finditer(text):
            name = match.group(1)
            if name not in found:
                found.append(name)
            if len(found) >= limit:
                return found
    return found


def _is_a_rendered_document(name: str) -> bool:
    """Whether this is one of the nine the workflow writes."""
    try:
        from app.analysis.document_manifest import is_rendered

        parts = Path(name).parts
        return len(parts) == 2 and parts[0].lower() == "docs" and is_rendered(parts[1])
    except Exception:  # noqa: BLE001 - the digest must survive anything
        return False


def _written_by(writer: str) -> str:
    """Who last changed a file, told from the reader's side.

    A stage is never told its own name, so "written by specialist_backend_2"
    shown to `specialist_backend_2` reads as a colleague's work. Observed: that
    stage exported one class in `app.js`, saw the digest name "a previous
    backend specialist" as the file's writer on the next call, planned its six
    changes from the top again, and sent the same first edit three more times.
    """
    try:
        from app.observability.transcript import _stage_from_config

        me = _stage_from_config("")
    except Exception:  # noqa: BLE001 - naming the writer is still true
        me = ""
    if me and writer == me:
        return " - last changed by you, in this stage"
    return f" - written by {writer}"


def _entry_for(root: Path, name: str, path: Path, text: str) -> list[str]:
    """One file, as the lines a later stage reads instead of the file itself.

    The digest used to print `app.js (348 lines): createTask, toggleTask` and
    stop. Two things were missing and both are why a later stage opened the
    file: what it is *for*, and how to *call* it.

    Measured across the 50 stored transcripts: 30% of all 4,001 reads were a
    later stage fetching bytes an earlier stage had already been given. See
    `app.analysis.project_memory`, which derives both fields from the file
    and asks no model for anything.

    A file with neither a header comment nor a callable surface prints
    exactly the one line it printed before, so nothing gets longer without
    saying something.
    """
    from app.analysis import project_memory

    # The count every file tool reports ("@@ lines 1-113 of 113 @@"). It was
    # newlines plus one, so a file ending in a newline - nearly all of them -
    # read one line longer here than in the read that followed, and a model
    # that tracks line counts had two numbers for one unchanged file.
    count = len(text.splitlines())
    head = f"  {name} ({count} lines)"
    owner = _owned_by_the_harness(root, name)
    if owner:
        # Marked where a stage looks on every call. Listed as an ordinary file,
        # the harness's server read as product: one run's lead planned work
        # orders to change it and its stages tried to run it 19 times.
        return [f"{head} - {owner}: {_what_to_do_with(owner, root, name)}"]
    try:
        changed_by = project_memory.who_changed(root, name)
        if changed_by:
            head += _written_by(changed_by)
        # Not for the nine. Every stage already knows what
        # `docs/milestone_plan.md` is, and its first heading is whatever that
        # stage's model happened to write: on one run it was "Milestone
        # Plan - The layout adapts cleanly to both mobile (<600px) and
        # desktop (1280px) viewports", which describes one bullet inside it.
        purpose = "" if _is_a_rendered_document(name) else project_memory.purpose_of(text, name)
        interface = (
            project_memory.interface_of(text)
            if path.suffix.lower() in _CODE_SUFFIXES or _LOOKS_LIKE_CODE.search(text[:400])
            else ""
        )
    except Exception:  # noqa: BLE001 - the digest must survive a bad file
        purpose, interface = "", ""
    out = [head]
    if purpose:
        out.append(f"      {purpose}")
    if interface:
        out.append(f"      {interface}")
    if not purpose and not interface and path.suffix.lower() in _CODE_SUFFIXES:
        # Fall back to the bare names rather than saying nothing at all.
        found = _symbols(text)
        if found:
            out[0] += ": " + ", ".join(found)
    return out


def _owned_by_the_harness(root: Path, name: str) -> str:
    try:
        from app.stacks.contract import owned_by_the_harness

        return owned_by_the_harness(root, name)
    except Exception:  # noqa: BLE001 - the digest must survive a bad contract
        return ""


def _a_later_sprint_s(root: Path, name: str) -> list[str]:
    """The criteria a locked suite file tests, when every one is a later sprint's. Never raises."""
    try:
        from app.acceptance.sprint_scope import later_sprints_files

        return later_sprints_files(root).get(name, [])
    except Exception:  # noqa: BLE001 - the plain label is the old behaviour
        return []


def _what_to_do_with(owner: str, root: Path | None = None, name: str = "") -> str:
    """What a stage may do with a file the harness owns."""
    from app.stacks import contract

    if owner == contract.LOCKED_SUITE and root is not None:
        later = _a_later_sprint_s(root, name)
        if later:
            # "read it for what the product must do" said a later sprint's
            # tests were this one's work. See `app.acceptance.sprint_scope`.
            return (
                f"tests of criteria a later sprint builds ({', '.join(later)}); they fail "
                "until then and are not this sprint's work; never change it"
            )
    return {
        # "the acceptance command runs it" was untrue of a unit test setup.
        contract.KEPT_SETUP: "the project's test commands run it; do not change it, execute it on its own or test it",
        contract.LOCKED_SUITE: "read it for what the product must do; never change it",
    }.get(owner, "not yours to change")


#: A language the suffix list does not name. `_CODE_SUFFIXES` is JS and
#: Python only, which left Go, Rust, Java, C# and the rest with no interface
#: line at all - and this harness is meant to build in all of them.
_LOOKS_LIKE_CODE = re.compile(
    r"^\s*(?:package\s+\w|fn\s+\w|func\s+\w|public\s+class|namespace\s+\w"
    r"|#include|using\s+\w+;|import\s+\w|module\s+\w|class\s+\w)",
    re.M,
)


def _in_reading_order(root: Path, names: list[str]) -> list[str]:
    """The project first, then documents, then everything else.

    Alphabetical order put dotfiles at the top, so the cut at `max_files` fell
    on the application: on one run's workspace the listing reached
    `simple-to-do-list-app/README.md` and stopped, hiding `app.js` behind
    "... and 13 more". The files a stage came here for must survive the cut.
    """
    try:
        from app.tools.repository import pinned_project_directory

        project = pinned_project_directory(root)
    except Exception:  # noqa: BLE001 - ordering must never fail the digest
        project = None

    def rank(name: str) -> tuple[int, str]:
        if project and name.startswith(f"{project}/"):
            return (0, name)
        if name.startswith("docs/"):
            return (1, name)
        return (2, name)

    return sorted(names, key=rank)


#: Names that are workspace plumbing rather than anything a stage can learn
#: from. A run's workspace is created with these already in it.
_NOT_EVIDENCE = {".gitignore", ".project-directory", ".gitkeep", ".gitattributes"}


def _nothing_here_is_evidence(names: list[str]) -> bool:
    """Whether the workspace holds only the plumbing it was created with.

    The measured case, and the one the empty-workspace branch does not reach.
    `product_manager` runs before anything is built, and its prompt tells it to
    ground every conclusion in repository evidence. It is handed a listing of
    one `.gitignore`, which is a listing and not an answer, and the opening
    move is a guess at a file a repository would usually have: measured across
    the transcripts, four runs and four `read_repository_file` calls, all of
    them `README.md`, all answered "File does not exist within the repository".

    One run is the proof this needs saying rather than listing. Its first
    model call carried the digest

        The workspace as it stands. This is what is there ...
          .gitignore (9 lines)

    and its first tool call was `read_repository_file('README.md')`.
    """
    return bool(names) and all(
        Path(name).name in _NOT_EVIDENCE or Path(name).name.startswith(".")
        for name in names
    )


def holds_nothing_yet(repo_root: str | Path) -> bool:
    """Whether the workspace is empty or holds only the plumbing it was created with - the two cases the digest
    tells a stage that the brief is the whole of the evidence. Raises when the workspace cannot be listed."""
    from app.tools.repository import list_repository_files

    names = list_repository_files(Path(repo_root))
    return not names or _nothing_here_is_evidence(names)


def _nothing_has_been_built(names: list[str]) -> bool:
    """Whether the listing holds documents and no application code.

    The state every stage before the first specialist is in, and the one that
    reads as "the product is missing" when it is only unwritten. Measured on
    one run's `architecture_review`, whose digest was

        docs/product_intake.md, docs/technical_specification.md,
        docs/technology_stack.md, docs/tools_and_models.md, .gitignore

    It spent a `read_file` on `/app.test.mjs` - a file its own specification
    plans - and then recorded a finding: "Specification references a test file
    'app.test.mjs' but the repository does not contain it ... it is missing
    from the current repo." At that stage nothing has been built by design, so
    that is a design document being marked down for not being an
    implementation.
    """
    from app.analysis.file_kinds import is_application

    # `is_application` answers True for `.gitignore`, which is reasonable for
    # the question it usually answers and wrong for this one: the seed files a
    # workspace is created with are not the product.
    return bool(names) and not any(
        is_application(name)
        and Path(name).name not in _NOT_EVIDENCE
        and not Path(name).name.startswith(".")
        for name in names
    )


#: The header and footer once a stage has already acted. See `_a_refresh`.
#:
#: It used to end "carry on from where you left off", and models read that as
#: being told they had been interrupted. It arrives after every tool result, so
#: they said so after every tool result: one run's `test_round_0` opened turn
#: after turn with "I'll continue from where I left off", once with "the
#: conversation has been fragmented across turns", restated its plan each time,
#: and ran the same browser install four times. Across runs the echo climbed
#: from about 1% of replies to 7%. Nothing was interrupted; the header now says
#: what it is and that nothing was.
#:
#: It also used to call itself "the same listing as before". The same run's
#: `specialist_ui_ux_1` edited `index.html` without changing its length, saw
#: the entry still read "(36 lines)", concluded "the workspace listing reflects
#: the original state before my edit", and read the file six more times. The
#: listing shows names and sizes, never contents, and now says so.
_REFRESH_HEADER = (
    "The workspace as it stands now, read from disk for this call. It is "
    "reference, not a new request, and nothing was interrupted: it is attached "
    "automatically to every call, and the conversation above it is unbroken. It "
    "shows names and line counts, not contents, so an edit that kept a file's "
    "length leaves its entry looking the same - the tool result of the edit is "
    "what tells you it was applied."
)
#: The same for a listing kept where it was sent (`notes_in_place`): it is sent once, not with every call.
_KEPT_HEADER = (
    "The workspace as it stood here, read from disk. It is reference, not a new request, and nothing was "
    "interrupted: the conversation above it is unbroken. It shows names and line counts, not contents, so an edit "
    "that kept a file's length leaves its entry looking the same - the tool result of the edit is what tells you it "
    "was applied."
)
_REFRESH_FOOTER = (
    "Nothing here asks you to read anything again. A file you have already "
    "read in this stage is still what that result showed you unless you or "
    "another stage has written it since, and the read tool says so when it has. "
    "Under each name is what the file is for and the calls it exposes, so a file "
    "you only need to call is one you do not have to open."
)


def _where_the_code_goes(root: Path) -> str:
    """The pinned project directory, as a line of the listing, or ""."

    Before any code exists the listing shows only `docs/`, so a specialist
    names the directory itself - and in parallel mode several did, differently.
    See `app.tools.repository.pin_the_directory_a_plan_names`.
    """
    try:
        from app.tools.repository import pinned_project_directory

        project = pinned_project_directory(root)
    except Exception:  # noqa: BLE001 - a hint must never fail the digest
        return ""
    if not project:
        return ""
    where = root / project
    if where.is_dir():
        # Created empty when it is pinned, so "is a directory" no longer means
        # anything has been written into it.
        try:
            empty = not any(where.iterdir())
        except OSError:
            empty = False
        if empty:
            return (
                f"  This run's project directory is '{project}/'. Every application file "
                "goes inside it; it is empty so far."
            )
        return f"  This run's project directory is '{project}/'. Every application file goes inside it."
    return (
        f"  This run's project directory is '{project}/'. Every application file "
        "goes inside it; it does not exist yet, and the first file written inside it "
        "creates it."
    )


#: The decision log, as the workflow keeps it.
DECISION_LOG = "docs/decision_log.md"
#: A decision log this short is quoted whole in the listing before anything is built; a longer one is listed only.
MOST_QUOTED_LINES = 80
MOST_QUOTED_CHARACTERS = 6_000
#: Said before the quoted log.
QUOTED_LOG = "docs/decision_log.md as it stands, quoted whole - there is no need to read it"


def _the_decision_log_quoted(root: Path, names: list[str]) -> str:
    """The decision log, quoted whole, for a listing made before any code is written; "" when it is not there or long.

    Measured over 15 runs (Fable review 2026-12-10, B6): `docs/decision_log.md`, 27-34 lines, was read 83 times by the
    stages before the specification and its review (every tools-and-models stage, the stack selector, the architect,
    the advisers), and 75 replies did nothing else; the listing named it and its size, never what it said.
    """
    if DECISION_LOG not in names:
        return ""
    try:
        text = (root / DECISION_LOG).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""
    if not text or len(text.splitlines()) > MOST_QUOTED_LINES or len(text) > MOST_QUOTED_CHARACTERS:
        return ""
    return f"\n\n{QUOTED_LOG}:\n<<<\n{text}\n>>>"


def render_workspace_digest(
    repo_root: str | Path, max_files: int = MAX_FILES, *, refresh: bool = False
) -> str:
    """One compact listing of what is in the workspace, or "" if nothing is.

    `refresh` is for every call after a stage's first: the listing is the same,
    but it is framed as a status line rather than as an opening brief. See
    `_a_refresh`.

    Never raises. A digest that fails a stage would cost far more than the
    calls it saves, so an unreadable workspace simply produces no digest and
    the agent explores the way it always did.
    """
    try:
        from app.tools.repository import is_command_line_code, list_repository_files
        from app.analysis.file_kinds import BINARY_SAID, holds_binary

        root = Path(repo_root)
        # Not the harness's copies of command-line code: it removes them itself, and listed they were deleted by hand.
        names = [name for name in list_repository_files(root) if not is_command_line_code(Path(name).name)]
    except Exception:  # noqa: BLE001 - see docstring
        logger.debug("Could not build a workspace digest for %s", repo_root, exc_info=True)
        return ""

    if not names:
        # An empty workspace is a fact, and saying nothing is not the same as
        # saying it.
        #
        # This branch is the rarer one: a run's workspace is seeded with a
        # `.gitignore`, so `names` is almost never empty and the listing below
        # is what `product_manager` actually sees. `_nothing_here_is_evidence`
        # carries the same sentence into that case, which is the one measured.
        #
        # The unreadable case above still produces nothing, because that one
        # genuinely is unknown - `list_repository_files` raises for a root that
        # is not there and returns `[]` only when it looked and found nothing.
        return (
            "The workspace is empty. Nothing has been built yet, so there is "
            "nothing to read and nothing to list - no README, no manifest, no "
            "existing implementation. The brief you were given is the whole of "
            "the evidence available to you. Do not spend a call confirming this."
        )

    lines: list[str] = []
    for name in _in_reading_order(root, names)[:max_files]:
        path = root / name
        try:
            if holds_binary(path):
                # Said, not "large": a build's output listed so was taken for a stray folder (LF.1703).
                lines.append(f"  {name} ({BINARY_SAID})")
                continue
            if path.stat().st_size > 512 * 1024:
                lines.append(f"  {name} (large)")
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        lines.extend(_entry_for(root, name, path, text))

    if not lines:
        return ""

    more = f"\n  ... and {len(names) - max_files} more" if len(names) > max_files else ""
    project_line = _where_the_code_goes(root)
    if project_line:
        lines.append(project_line)
    if _nothing_has_been_built(names) and not _nothing_here_is_evidence(names):
        return (
            "The workspace as it stands:\n"
            + "\n".join(lines)
            + "\nNo application code has been written yet - these are the "
            "workflow's own documents. Anything a specification names is "
            "planned, not present, so do not read for it or record its absence "
            "as a defect; the stages after this one write it."
            + _the_decision_log_quoted(root, names)
        )
    if _nothing_here_is_evidence(names):
        return (
            "The workspace holds nothing but the files it was created with:\n"
            + "\n".join(lines)
            + "\nNothing has been built yet - there is no README, no manifest "
            "and no existing implementation to consult. The brief you were "
            "given is the whole of the evidence available to you. Do not spend "
            "a call looking for a file a repository would usually have."
        )
    if refresh:
        return _REFRESH_HEADER + "\n" + "\n".join(lines) + more + "\n" + _REFRESH_FOOTER
    return (
        "The workspace as it stands. This is what is there - you do not need to "
        "list the directories to find out:\n" + "\n".join(lines) + more + "\n"
        "Read the files you actually need. Under each name is what that file "
        "says it is for and the calls it exposes, taken from the file itself - "
        "so a file you only need to CALL or to know ABOUT is one you do not "
        "have to open."
    )


_WRITERS = ("write_artifact", "edit_artifact", "write_file", "edit_file", "replace_lines", "delete_artifact")
MOST_KNOWN = 30


def _get(message: Any, key: str) -> Any:
    return message.get(key) if isinstance(message, dict) else getattr(message, key, None)


_A_NUMBERED_LINE = re.compile(r"^\s*(\d+)(?:\t|  )", re.M)


def _lines_a_read_showed(content: str) -> tuple[int, int] | None:
    """The first and last line numbers a `read_file` result carries; None when it numbers none."""
    found = [int(n) for n in _A_NUMBERED_LINE.findall(content)]
    return (min(found), max(found)) if found else None


def _joined(ranges: list[tuple[int, int]]) -> str:
    """Ranges of lines, merged where they touch, as "1-200, 300-340"."""
    merged: list[list[int]] = []
    for start, end in sorted(ranges):
        if merged and start <= merged[-1][1] + 1:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return ", ".join(f"{a}\u2013{b}" for a, b in merged)


_SAVED_AS = re.compile(r"full output saved as ([\w.\-/]+?)(?=[\s\]\"\\;,]|$)")
_FILES_CHANGED = re.compile(r'"files_changed":\s*(\[[^\]]*\])')


def _files_a_command_changed(content: str) -> list[str]:
    """The workspace files a command's result says it changed; [] when it names none."""
    found = _FILES_CHANGED.search(content or "")
    if not found:
        return []
    try:
        named = json.loads(found.group(1))
    except ValueError:
        return []
    return [str(p).lstrip("/") for p in named if isinstance(p, str) and not p.startswith("... and ")]


def _no_text_here(content: str) -> bool:
    """Whether a read's result holds no text of the file: the project memory's pointer, or a read taken out."""
    from app.agents.old_reads_stubbed import TAKEN_OUT
    from app.agents.project_memory import HELD_POINTER

    return HELD_POINTER in content or TAKEN_OUT in content


def _opens_on_a_summary(messages: list[Any]) -> bool:
    """Whether the conversation opens on a summary of the calls before it (`compaction`)."""
    from app.agents.compaction import KEPT_REQUEST

    for message in messages:
        if (_get(message, "type") or _get(message, "role")) == "system":
            continue
        kwargs = _get(message, "additional_kwargs") or {}
        return isinstance(kwargs, dict) and (KEPT_REQUEST in kwargs or kwargs.get("lc_source") == "summarization")
    return False


def already_known(messages: list[Any], after: int = 0) -> str:
    """What this conversation already holds, from its own calls: a line for the end of each call; "" if nothing.

    17-47% of tool calls across runs were exact repeats, most of them reads of
    a file the conversation already had (Initiative R). The pointer and the
    withholding rungs answer a repeat after it is made; this names, where the
    model reads last, what it already has - each file it read and whether a
    write here changed it since, each command it ran and how it ended - so the
    repeat is not needed. Built from the messages alone, so it is the same
    bytes for the same conversation. With `after`, only what the calls after that
    one added or changed.
    """
    calls: dict[str, tuple[int, str, dict]] = {}
    order = 0
    for message in messages:
        if _get(message, "type") == "ai" or _get(message, "role") == "assistant":
            for call in _get(message, "tool_calls") or []:
                order += 1
                calls[str(call.get("id") or "")] = (order, str(call.get("name") or ""), call.get("args") or {})
    read_at: dict[str, int] = {}
    read_lines: dict[str, list[tuple[int, int]]] = {}
    written_at: dict[str, int] = {}
    by_a_command: set[str] = set()
    ran: dict[str, tuple[int, str]] = {}
    for message in messages:
        if not (_get(message, "type") == "tool" or _get(message, "role") == "tool"):
            continue
        n, name, args = calls.get(str(_get(message, "tool_call_id") or ""), (0, "", {}))
        content = str(_get(message, "content") or "")
        if not n:
            continue
        path = str(args.get("file_path") or args.get("relative_path") or args.get("path") or "").strip().lstrip("/")
        failed = content.lstrip().startswith(("Error", '{"error"', "Refusing"))
        if name in ("read_file", "read_repository_file") and path and not failed:
            # What the read covered, so "already read" does not mean the whole
            # file when it was lines 1-200 of 640 (Initiative AO.9).
            shown = _lines_a_read_showed(content)
            # A read answered with a pointer to the project memory, or taken out to keep the conversation small, put
            # no text here to scroll up to (LF.1424): measured on one run, "database.py (call 2)" named a pointer.
            if not _no_text_here(content):
                read_at[path] = n
                if shown:
                    read_lines.setdefault(path, []).append(shown)
        elif name in _WRITERS and path and not failed:
            written_at[path] = n
            by_a_command.discard(path)
            read_lines.pop(path, None)  # what was read is no longer what is there
        elif name == "run_terminal_command":
            command = args.get("command")
            text = " ".join(command) if isinstance(command, list) else str(command or "")
            found = re.search(r'"returncode":\s*"?(-?\d+)', content)
            how = f"exit {found.group(1)}" if found else ("refused" if failed else "ran")
            # Where its whole output is, when it was cut: measured live, a stage
            # read "call 7" from this line and asked `read_command_output` for
            # "call 7", which names no output.
            saved = _SAVED_AS.search(content)
            ran[text[:100]] = (n, f"{how}; full output: read_command_output('{saved.group(1)}')" if saved else how)
            # A file the command rewrote is no longer what was read (Initiative AO.9).
            for changed in _files_a_command_changed(content):
                written_at[changed] = n
                by_a_command.add(changed)
                read_lines.pop(changed, None)
    if after:
        read_at = {p: n for p, n in read_at.items() if max(n, written_at.get(p, 0)) > after}
        ran = {command: told for command, told in ran.items() if told[0] > after}
    if not read_at and not ran:
        return ""
    # After a summary the calls before it are gone, and the count starts again from it (LF.1424): measured on one
    # run, "(call 2)" named a read the summary had deleted, and the fixer read the file again.
    since = ", calls counted from its summary" if _opens_on_a_summary(messages) else ""
    lines = []
    if read_at:
        shown = sorted(read_at.items(), key=lambda kv: -kv[1])[:MOST_KNOWN]
        lines.append(f"Files already in this conversation{since} (scroll up rather than read again): " + ", ".join(
            f"{p} (call {n}{'; lines ' + _joined(read_lines[p]) if read_lines.get(p) else ''}"
            f"{'; changed by your ' + ('command' if p in by_a_command else 'write') + ' at call ' + str(written_at[p]) if written_at.get(p, 0) > n else ''})"
            for p, n in shown
        ))
    if ran:
        shown = sorted(ran.items(), key=lambda kv: -kv[1][0])[:MOST_KNOWN // 2]
        lines.append(f"Commands already run here{since}: " + "; ".join(f"`{c}` -> {how} (call {n})" for c, (n, how) in shown))
    return "\n".join(lines)


def _a_refresh(messages: list[Any]) -> bool:
    """Whether the stage has already acted, so the digest is a refresh.

    The digest is appended as the last message of every call, which is the
    right place for the prefix cache - the conversation before it is unchanged
    call to call - and the wrong place for its old wording. The last message a
    model reads is the one it answers, and the old one ended "Read the files you
    actually need." After a tool result, that is an instruction to read.

    It was obeyed. On one run `specialist_backend_1` wrote `app.js` at
    06:26:02 and then opened seven of its next nine turns as though arriving for
    the first time - "Both files already exist from a prior run. Let me read...
    and verify" - re-issuing the same `read_file` pair, `wc -l`, `node --check`
    and `grep innerHTML` while its history grew from 32 messages to 51. Across
    the twelve runs before it, 20 to 49% of every `read_file` was answered with
    content the stage already had.

    So once the model has replied at least once, the listing is still sent, and
    still current, but framed as a status line and without the instruction.
    Keyed on an AI message being present rather than on a message count,
    because a carried-over summary or a restart note can put several messages
    in front of a stage that has not yet done anything.
    """
    for message in messages:
        kind = getattr(message, "type", None)
        if kind is None and isinstance(message, dict):
            kind = message.get("role") or message.get("type")
        if kind in ("ai", "assistant"):
            return True
    return False


def build_workspace_digest_middleware(repo_root: str) -> Any:
    """Middleware that hands a stage the workspace listing on every call.

    Built as middleware rather than added to each request builder because there
    are thirteen of those, and reaching twelve of thirteen is the specific
    mistake this codebase has made four times.

    On EVERY call, not just the first. Injected once, the listing is in the
    opening request and nowhere afterwards - `override` does not write it to
    stored history - so from the second call the agent has no map and goes
    looking again. Measured on one run's `principal_architect`: six
    identical `ls {'path': '/'}` and four `ls` of a project directory that did
    not exist yet, in one stage, against a digest that had already said what
    was there. It is also why the listing count fell only 43% (46 to 26) when
    this middleware shipped rather than to nearly nothing.

    Re-injecting costs one copy per request and accumulates nothing, because
    `override` applies to that call alone. It is also always current, so an
    agent sees the files it has just written - which the first-call-only
    version could never show.

    This does not address a re-READ of a file's contents; a listing is not
    content. Those were measured separately and are not eviction: compaction
    triggers at 70,200 tokens and the largest stage of one run carried
    about 22,600, with no compaction in the logs at all.
    """
    from langchain.agents.middleware import AgentMiddleware

    class WorkspaceDigestMiddleware(AgentMiddleware):
        """Append the digest to the opening request, not to stored history."""

        name = "WorkspaceDigestMiddleware"

        def __init__(self) -> None:
            super().__init__()
            # Behind `UNCHANGED_LISTING_AS_ONE_LINE`: where each conversation's listing was last sent in full.
            self._listings = KeptListings()
            # Behind `NOTES_KEPT_IN_PLACE`: the notes sent, for a conversation outside a graph run.
            self._notes: dict = {}

        def _with_notes_kept(self, messages: list[Any], digest: str, say_known: bool) -> list[Any]:
            """The listing where it was first sent and what changed since, then what the conversation already holds."""
            listing = digest.replace(_REFRESH_HEADER, _KEPT_HEADER)
            root = Path(repo_root)
            sent = notes_in_place.with_notes(
                messages, "listing", self._notes,
                notes_in_place.listing_note(listing, lambda name: (root / name).exists()))
            if not say_known:
                return sent
            return notes_in_place.with_notes(
                sent, "known", self._notes,
                notes_in_place.known_note(lambda after: already_known(messages, after), _calls_in(messages)))

        def wrap_model_call(self, request: Any, handler: Callable[[Any], Any]) -> Any:
            messages = getattr(request, "messages", None)
            if not isinstance(messages, list):
                return handler(request)
            if os.environ.get("WORKSPACE_DIGEST", "1").lower() in ("0", "false", "off"):
                return handler(request)
            digest = render_workspace_digest(repo_root, refresh=_a_refresh(messages))
            known = ""
            if os.environ.get("ALREADY_KNOWN", "1").lower() not in ("0", "false", "off"):
                known = already_known(messages)
            kept = None
            try:
                if notes_in_place.kept_in_place_switch.enabled():
                    kept = request.override(messages=self._with_notes_kept(messages, digest, bool(known)))
                elif digest and listing_once_switch.enabled():
                    kept = request.override(messages=self._listings.sent_with(messages, digest, known))
            except Exception:  # noqa: BLE001 - the call as it was below
                logger.debug("Could not keep the workspace notes in place", exc_info=True)
            if kept is not None:
                # Outside the `try`: a model call that fails is the caller's to see, not to be made again here.
                return handler(kept)
            if known:
                digest = f"{digest}\n\n{known}" if digest else known
            if not digest:
                return handler(request)
            try:
                request = request.override(
                    messages=[*messages, {"role": "user", "content": digest}]
                )
            except Exception:  # noqa: BLE001 - never fail a call over a hint
                return handler(request)
            return handler(request)

    return WorkspaceDigestMiddleware()


#: The switch that sends an unchanged listing as one line (the serving review of 2026-12-21, item 4, LF.2329).
LISTING_ONCE_NAME = "UNCHANGED_LISTING_AS_ONE_LINE"
#: How the one line opens: also its firing signal, in the model's request.
UNCHANGED_SAID = "The workspace is unchanged since the listing above"
#: The conversations whose listing's place is kept, per middleware.
MOST_CONVERSATIONS_KEPT = 8


class _ListingOnce:
    """`UNCHANGED_LISTING_AS_ONE_LINE` as the switch registry reads one: off in code, off in the compose file."""

    ON_BY_DEFAULT = False
    #: What the admin page says this switch does.
    explanation = ("The workspace listing sent with every call is kept where it was first sent in a conversation, and "
                   "while the workspace is unchanged the call ends with one line pointing to it instead of the whole "
                   "listing again, so the request's opening stays the same and is not computed again. Measured: the "
                   "note averaged 1,460 tokens and was new on each of about 6,200 follow-up calls a day.")

    @staticmethod
    def enabled() -> bool:
        from app.switches import is_on

        return is_on(LISTING_ONCE_NAME, _ListingOnce.ON_BY_DEFAULT)


listing_once_switch = _ListingOnce()


def _fingerprint(messages: list[Any]) -> str:
    """One digest of `messages`' roles, text and calls: equal only for the same messages."""
    hashed = hashlib.sha256()
    for message in messages:
        hashed.update(json.dumps([
            _get(message, "type") or _get(message, "role"), _get(message, "content"),
            [(c.get("id"), c.get("name"), c.get("args")) for c in (_get(message, "tool_calls") or []) if isinstance(c, dict)],
            _get(message, "tool_call_id"),
        ], default=str, sort_keys=True).encode("utf-8", "replace"))
    return hashed.hexdigest()


def _calls_in(messages: list[Any]) -> int:
    return sum(len(_get(message, "tool_calls") or []) for message in messages
               if _get(message, "type") == "ai" or _get(message, "role") == "assistant")


def unchanged_line(calls_before: int) -> str:
    """The line a call ends with while the workspace is as the listing kept above it showed."""
    where = f"given after call {calls_before}" if calls_before else "given before your first call"
    return (f"{UNCHANGED_SAID}, {where}: the same files and line counts, read from disk again for this call. That "
            "listing is still current, so there is no need to list the directories.")


class KeptListings:
    """Where each conversation's workspace listing was last sent whole (behind `UNCHANGED_LISTING_AS_ONE_LINE`).

    The listing was a last message of every call, never stored in the conversation, so the next call's request
    parted from the last one's where the old listing had been, and the listing was computed again each call: measured
    on one server, 1,460 tokens on average, new on each of about 6,200 follow-up calls a day. Here a listing is sent
    whole when it changed, as its own message, and while it stays the same it is sent again at that same place,
    followed by the conversation since, and the call ends with one line saying it is unchanged and where it is. The
    model still has the whole listing in every request (it was added to stop repeated listing calls); the request's
    opening through the listing is the same as the last call's. Kept only while the conversation before the listing
    is the same messages and a reply follows it; anything else - a summary, a folded result, a reply not yet given -
    sends the listing whole at the end, as before.
    """

    def __init__(self) -> None:
        self._kept: dict[str, tuple[int, str, str]] = {}
        self._lock = threading.Lock()

    def sent_with(self, messages: list[Any], listing: str, known: str) -> list[Any]:
        """The messages this call is sent: `messages` with the listing and what the conversation already holds."""
        key = _fingerprint(messages[:1])
        with self._lock:
            kept = self._kept.get(key)
        if kept is not None:
            place, before, was = kept
            if (was == listing and 0 < place < len(messages)
                    and (_get(messages[place], "type") == "ai" or _get(messages[place], "role") == "assistant")
                    and _fingerprint(messages[:place]) == before):
                line = unchanged_line(_calls_in(messages[:place]))
                return [*messages[:place], {"role": "user", "content": listing}, *messages[place:],
                        {"role": "user", "content": f"{line}\n\n{known}" if known else line}]
        with self._lock:
            self._kept[key] = (len(messages), _fingerprint(messages), listing)
            while len(self._kept) > MOST_CONVERSATIONS_KEPT:
                self._kept.pop(next(iter(self._kept)))
        return [*messages, {"role": "user", "content": listing},
                *([{"role": "user", "content": known}] if known else [])]


__all__ = [
    "FIRST_CALL_MESSAGES",
    "KeptListings",
    "LISTING_ONCE_NAME",
    "MAX_FILES",
    "UNCHANGED_SAID",
    "build_workspace_digest_middleware",
    "holds_nothing_yet",
    "listing_once_switch",
    "render_workspace_digest",
    "unchanged_line",
]


declare_switch(
    "UNCHANGED_LISTING_AS_ONE_LINE", "Context and cost",
    reader="listing_once_switch",
    signal=UNCHANGED_SAID,
    review_by="2027-02-15",
)
