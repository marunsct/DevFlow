"""The workspace an agent sees, without the machinery that runs it.

The sandbox points HOME at `.agent-home` inside the workspace, so npm, pip and
cargo caches land per-run instead of in a directory every run shares. In
container mode that placement is not a choice: only the workspace is mounted,
so anything a command writes has to be inside it.

The cost is that it is also inside everything an agent looks at. Measured on
one run: 42 tool results across ten stages carried `.agent-home`, every
`ls /` opened with it, and one `npm install` had left 26 cache blobs with
sha512 filenames. `list_repository_files` was taught to skip it; `ls`, `glob`
and `grep` come from the deep-agent filesystem backend and were not.

This wraps that backend so all three agree. It is the agent's *view* that
changes - the directory is still there, still writable, and the sandbox still
uses it - which is the distinction that matters: hiding it from a listing must
not mean a command cannot write to it.
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
import threading
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

from deepagents.backends.filesystem import FilesystemBackend
from app.analysis.document_manifest import not_rendered_yet
from app.analysis.walk import directories_under, files_under
from app.stacks.languages import holds_installs

#: Directory names hidden from an agent's view of the workspace. Sourced from
#: the repository tools so the two listings cannot drift apart.
from app.agents.workspace_paths import the_same_place

logger = logging.getLogger(__name__)
from app.tools.repository import (
    IGNORED_DIRECTORIES,
    NOT_SEARCHED_FOR_A_STAGE,
    is_command_line_code,
    is_harness_momentary,
)



#: Beyond this, a suggestion is a list rather than an answer.
MAX_SUGGESTIONS = 3


def _basename(path: str) -> str:
    return os.path.basename(str(path).rstrip("/")) or str(path)


class _Suggesting:
    """Turn "not found" into "not found, and here is where it is".

    An agent that guesses a path prefix gets an error naming the path it
    invented and nothing else, so it guesses again. Measured across the stored
    runs, the guesses are `/home/user/...`, `/workspace/...`, the project
    directory at the root, and the host path; and the file it wants almost
    always exists. On one run - the run that died of gate exhaustion -
    72 reads failed and 56 of them (77%) named a file that was in the
    workspace under a different path.

    The lookup is by basename, which is the part an agent gets right. It costs
    one directory walk on a path that has already failed, and nothing at all
    on the normal path.
    """

    def _what_is_in_it(self, wanted: str) -> str:
        """The entries of `wanted`, when `wanted` is a directory that exists.

        A model that reads a directory is asking what is in it. Answering "that
        is a directory" is true and is not the answer - measured on
        one run, where `specialist_backend_3` read
        `/simple-to-do-list-app/tests` four times and was told four times that
        a directory of that name existed there. Listing it costs one `iterdir`
        on a call that has already failed.
        """
        root = getattr(self, "cwd", None)
        if not root:
            return ""
        try:
            target = Path(root) / str(wanted).lstrip("/")
            if not target.is_dir():
                return ""
            entries = sorted(
                (f"{child.name}/" if child.is_dir() else child.name)
                for child in target.iterdir()
                if child.name not in IGNORED_DIRECTORIES
            )
        except Exception:  # noqa: BLE001 - a hint must never fail the call
            return ""
        if not entries:
            return (
                f" '{wanted}' is a directory, and it is empty. Reading a "
                "directory is not possible; read one of the files in it."
            )
        shown = ", ".join(entries[:MAX_DIRECTORY_ENTRIES])
        more = (
            ""
            if len(entries) <= MAX_DIRECTORY_ENTRIES
            else f" and {len(entries) - MAX_DIRECTORY_ENTRIES} more"
        )
        return (
            f" '{wanted}' is a directory, not a file. It contains: {shown}{more}. "
            "Read one of those instead."
        )

    def _where_this_stage_moved_it(self, wanted: str) -> str:
        """The exact new name, when this stage renamed the file itself.

        `_where_it_actually_is` searches by basename, which is the part an
        agent usually gets right - but a rename that changes the extension
        changes the basename too, so it finds nothing. Measured on one
        run: `specialist_backend_0` moved `test/loadTasks.test.mjs` to
        `test/loadTasks.test.js`, then spent a read and an edit on the old
        name, each answered only "not found". That stage ran 47 model calls
        against a next-longest of 10.

        This memo is exact rather than a guess, so it goes first.
        """
        try:
            from app.tools.seen_content import where_this_stage_moved_it

            destination = where_this_stage_moved_it(str(wanted).lstrip("/"))
        except Exception:  # noqa: BLE001 - a hint must never fail the call
            return ""
        if not destination:
            return ""
        return (
            f" This stage moved that file to '/{destination}'. Read that "
            "instead - the old name is gone because you renamed it."
        )

    def _where_it_actually_is(self, wanted: str) -> str:
        root = getattr(self, "cwd", None)
        name = _basename(wanted)
        if not root or not name:
            return ""
        # A name with no extension is a directory name, which is what `ls`
        # misses: one run asked for `/simple-to-do-list-app` four times.
        want_file = "." in name
        try:
            found = [
                str(candidate.relative_to(root))
                for candidate in (
                    files_under(root, NOT_SEARCHED_FOR_A_STAGE, name)
                    if want_file
                    else directories_under(root, NOT_SEARCHED_FOR_A_STAGE, name)
                )
                if (candidate.is_file() if want_file else candidate.is_dir())
                and not any(part in NOT_SEARCHED_FOR_A_STAGE for part in candidate.parts)
            ]
        except Exception:  # noqa: BLE001 - a hint must never fail the call
            return ""
        if not found:
            return ""
        kind = "a file" if want_file else "a directory"
        shown = ", ".join(f"/{path}" for path in sorted(found)[:MAX_SUGGESTIONS])
        more = "" if len(found) <= MAX_SUGGESTIONS else f" and {len(found) - MAX_SUGGESTIONS} more"
        return (
            f" There is {kind} of that name at {shown}{more}. "
            "Every path is relative to the workspace root, which is '/'."
        )

    def _the_one_path_it_meant(self, wanted: str) -> str:
        """The workspace path this request unambiguously names, or "".

        `_where_it_actually_is` already finds the file and says where it is. It
        then returns an error, and the stage spends a model call re-asking with
        the path it was just handed.

        Measured on the run of 2026-09-21. `technical_lead` asked for
        `/home/user/workspace/task-manager/package.json`,
        `/home/user/workspace/task-manager/style.css`,
        `/home/user/task-manager/style.css` and
        `/home/user/task-manager/package.json` - four reads, four errors, each
        one naming the real path in its own message. The container path prefix
        is invented; everything after it was right.

        Resolved only when the answer cannot be wrong:

        - exactly one file in the workspace carries that basename, so there is
          nothing to choose between, and
        - the path asked for *ends with* that workspace path, so the request
          agrees with the answer about the directory as well as the name.

        `/home/user/workspace/task-manager/app.js` ends with
        `task-manager/app.js`, so the only thing wrong with it is a prefix the
        agent imagined. A bare `/app.js` that happens to be unique does not end
        with `task-manager/app.js` and is left alone: the agent may have meant a
        file at the root that does not exist, and silently reading a different
        one is the wrong kind of helpful.

        The candidate comes from an `rglob` rooted at the workspace, so the file
        resolved is inside it by construction - this widens what a path may be
        *spelled* as, never what it may reach.
        """
        root = getattr(self, "cwd", None)
        name = _basename(wanted)
        if not root or not name:
            return ""
        try:
            found = [
                str(candidate.relative_to(root))
                for candidate in files_under(root, NOT_SEARCHED_FOR_A_STAGE, name)
                if candidate.is_file()
                and not any(part in NOT_SEARCHED_FOR_A_STAGE for part in candidate.parts)
            ]
        except Exception:  # noqa: BLE001 - a convenience must never fail the call
            return ""
        if len(found) != 1:
            return ""
        here = found[0].replace("\\", "/")
        asked = str(wanted).replace("\\", "/").lstrip("/")
        if asked == here or ("." not in name and "/" not in here):
            # A name with no extension (`Gemfile`, `Makefile`) is served only
            # where the request also agrees about a directory.
            return ""
        if asked.endswith(here) or self._only_the_project_directory_left_off(asked, here):
            return "/" + here
        return ""

    @staticmethod
    def _only_the_project_directory_left_off(asked: str, here: str) -> bool:
        """Whether `asked` is `here` written relative to its top-level folder.

        The mirror of an invented prefix: a path written from inside the
        project, not from the workspace root. One run's `defect_fix_2_3` asked
        for `tests/e2e/todo-app.spec.ts`, was told "There is a file of that name
        at /todo-list/tests/e2e/todo-app.spec.ts", and spent a call asking for
        exactly that.

        Held to the same bar as the prefix case. The one missing piece must be
        a single top-level directory, and the request must name at least one
        directory of its own, so every directory it names agrees with the
        answer. A bare `app.js` is still left alone, for the reason the caller
        gives.
        """
        if "/" not in asked:
            return False
        top, _, rest = here.partition("/")
        return bool(top) and rest == asked


#: How many identical read failures to let pass before saying so. One repeat is
#: ordinary - a stage may reasonably look twice while it works out what to
#: build. The second is the one worth mentioning, matching the threshold the
#: repeated-query middleware uses for every other tool.
READ_FAILURES_BEFORE_SAYING_SO = 1

#: Entries to name when a read lands on a directory. Enough to answer "what is
#: in here", short of reprinting a `node_modules`.
MAX_DIRECTORY_ENTRIES = 30

#: The most entries one `ls`, `glob` or `grep` hands the model. A directory of
#: a large codebase holds thousands, and deepagents stops a listing only at
#: 80,000 characters - about 20,000 tokens, most of this model's window - of
#: paths no one reads past the first screen. A small project's listings are
#: never this long, so they come back exactly as before.
MOST_ENTRIES_SHOWN = 200
#: The last entry of a listing cut at `MOST_ENTRIES_SHOWN`.
THE_REST_NOT_LISTED = (
    "... and {more} more entries, not listed here. List one of the folders above, or glob a "
    "pattern, to find the one you need."
)

#: After this many identical reads of unchanged bytes, say so. The second read
#: of a file is ordinary - a model checks its work. The sixth is a loop.
REPEATS_BEFORE_SAYING_SO = 2

#: After this many, stop returning the bytes and say where they already are.
#:
#: The note above is the right first response and it is not always the last
#: one. Measured on one run's `specialist_backend_1`: eleven reads of
#: `/docs/architecture_review.md`, byte-identical, in one stage, each answered
#: with a note saying so and each followed by another. One run did
#: seventeen of `app.js`.
#:
#: This codebase's escalation everywhere else is hint, note, refuse, and the
#: refusal is safe here for a reason particular to reads: it applies only to a
#: request for *the same bytes* of an *unchanged* file. Any other range still
#: returns content, so a model that has genuinely lost the text has a way back
#: that a loop does not take.
#:
#: Measured across all 50 stored transcripts, counting how often one stage was
#: handed byte-identical content for one unchanged file:
#:
#:     read once   3,013 (file, stage) pairs      read 4 times   39
#:     twice         293                          5 times        25
#:     three times    87                          6 or more      9
#:
#: At 5 this withholds 20 reads across those fifty runs. At 3 it withholds
#: 127, which is about two and a half model calls per run, and on the model
#: these runs use a call costs three and a half minutes.
#:
#: Not 2, which would withhold 287 - because `REPEATS_BEFORE_SAYING_SO` is
#: also 2 and the withholding is tested first, so the note rung would never
#: fire at all. The note is the most-obeyed rung this codebase has measured
#: (91%, against 58% for withholding), and skipping straight past it to the
#: harsher one is the mistake the escalation ladder in
#: `REPEATED_READS_BEFORE_NAMING_THE_EXIT` documents.
#:
#: Three is safe because of what has already happened by then: the model has
#: been handed these exact bytes three times and told about it once, the file
#: has not changed (the count is keyed on the file's identity, so a write
#: resets it), and any other line range still returns content. The
#: withholding message also carries the file's length and its first and last
#: lines, so a stage whose context was compacted away still has an anchor.
READS_BEFORE_WITHHOLDING = 3

#: Earlier reads of the same window of an unchanged file before the next is
#: answered with where those lines already are, not the lines (Initiative AQ):
#: one, so the second asking is the first one spared. Measured on a medium run,
#: 431 identical `read_file` calls came after every other guard.
WINDOWED_REPEATS_BEFORE_POINTING = 1

#: Repeated reads across ALL files in a stage before the notice stops being
#: about the file and starts being about the stage.
#:
#: Both rungs above are per file, and a stage that cycles three files reaches
#: neither quickly. Measured live on one run: `specialist_ui_ux_0`,
#: restarted on a fresh conversation, made 55 reads of which 50 were files the
#: previous attempt had already read, cycling `index.html`, `app.js` and
#: `styles.css` about a dozen times. Both per-file rungs fired - 24 notes and
#: 19 withholdings across the run - and it kept going until the model-call
#: budget stopped it.
#:
#: Deliberately NOT a harsher rung. Measured across all 50 transcripts, every
#: notice that takes something away does worse than the note above it:
#:
#:     note, read repeat   91%    withhold the content  58%
#:     note, write unchanged 64%  refuse the call       38%
#:
#: The order is inverse to harshness, and the working explanation is that a
#: note leaves the model able to act while the harsher rungs do not. So this
#: rung adds information rather than removing more: it names the exit, which
#: is the one thing none of the others say.
REPEATED_READS_BEFORE_NAMING_THE_EXIT = 6

#: Repeated reads across all files before a redundant read stops succeeding.
#:
#: Every rung below this one is a notice attached to a successful result, and
#: measured across the stored transcripts, notices do not stop the reading:
#:
#:     after a note      27.3% read the same file again,   31% did any work
#:     after a withhold  30.0% read the same file again,   61.5% read a
#:                       *different* file, and 8% did any work
#:     after the exit    93.0% read again
#:     notice above
#:
#: The exit notice fired 515 times across 29 stages, and
#: `one run`'s `specialist_ui_ux_0` received it 115 times. Withholding
#: the bytes reduces what a redundant read costs and moves the stage to a
#: different file rather than to work; naming the exit is ignored outright.
#:
#: What does move this model is an error. The `node -e` refusal was answered
#: by writing the code to a file 49% of the time and retried in the same shape
#: 9% of the time - the opposite profile - because a refusal arrives in the
#: channel the model reads as "that did not work", and a withheld result
#: arrives as a success.
#:
#: So past this, a read that would return nothing the stage has not already
#: been given fails instead of succeeding quietly. Twice the exit-notice
#: threshold, and derived from it rather than written again, so the two cannot
#: drift apart: by the time this fires the stage has been handed the exit at
#: least six times and gone on reading.
#:
#: Narrow, in the way that makes it safe: it applies only to a read that is
#: provably redundant - the same bytes, or a range already served, of a file
#: that has not changed since. A read of anything new always succeeds, so a
#: stage that has genuinely lost its context has a way back that a loop does
#: not take.
REPEATED_READS_BEFORE_REFUSING = REPEATED_READS_BEFORE_NAMING_THE_EXIT * 2

#: The opening words of that refusal, named here so the middleware that counts
#: them cannot drift from the backend that writes them. Counting a message by
#: a phrase written somewhere else is how a marker goes stale silently.
READ_REFUSED_MARKER = "Refusing to read"
#: The words a read opens with when its content is held back as a repeat. It
#: is a refusal in all but name, and counted as one (`settled_answer._refused_reads`).
READ_WITHHELD_MARKER = "has given you these same bytes"
#: Carried by every refusal of a read decided for its own file - lines the conversation holds, a file the memory holds
#: whole, lines this visit already ran while reading was withheld - so the rung that takes the read tool away whole
#: does not count it (`settled_answer._refused_reads`, LF.1860). Measured on a medium run: three such refusals of one
#: config file after a summary took a thinking-off stage's read tool for the rest of it.
READ_REFUSED_FOR_ITS_FILE = "Only this read is refused"


#: Lines of the withheld file shown at each end, so the message is an anchor
#: rather than only a refusal.
ANCHOR_LINES = 3


def _times(count: int) -> str:
    """"21st", not "21th".

    Both notices that count a repeat built the ordinal by appending "th", so a
    stage on its 21st, 22nd or 23rd read was told "21th", "22th", "23th" - as
    were the first three of anything. Seen through one run, whose
    `specialist_ui_ux_0` reached "22th". These strings are read by a language
    model, and a sentence that cannot count is a poor argument that it has read
    something enough times.
    """
    if count % 100 in (11, 12, 13):
        return f"{count}th"
    suffix = {1: "st", 2: "nd", 3: "rd"}.get(count % 10, "th")
    return f"{count}{suffix}"


def _an_anchor_to_what_was_withheld(text: str) -> str:
    """The shape of the file whose content was not repeated.

    Withholding assumes the model can scroll back to a result it was given
    earlier in the stage. Usually it can. It cannot when the conversation has
    been compacted since, and that is exactly the case where a stage would
    otherwise be told "you already have it" about text that is no longer
    anywhere it can see.

    So the withholding carries the file's length and its first and last few
    lines. A model that still has the earlier result loses nothing; one that
    does not has enough to recognise the file, confirm it has not changed,
    and ask for the line range it needs - which is never withheld, because a
    different range is different bytes.
    """
    lines = (text or "").splitlines()
    if not lines:
        return ""
    if len(lines) <= ANCHOR_LINES * 2:
        # Short enough that the anchor would be the whole file anyway.
        # Withholding a six-line file saves nothing and costs clarity, so
        # this rung quietly becomes a note for files that small.
        shown = "\n".join(f"  {n:>4} | {line[:100]}" for n, line in enumerate(lines, 1))
        return f"\n(All {len(lines)} lines of it, unchanged:\n{shown}\n)"
    head = "\n".join(f"  {n:>4} | {line[:100]}" for n, line in enumerate(lines[:ANCHOR_LINES], 1))
    tail_from = len(lines) - ANCHOR_LINES + 1
    tail = "\n".join(
        f"  {n:>4} | {line[:100]}"
        for n, line in enumerate(lines[-ANCHOR_LINES:], tail_from)
    )
    return (
        f"\n(It is {len(lines)} lines, unchanged. It begins and ends:\n"
        f"{head}\n   ... |\n{tail}\n"
        "Ask for a line range if you need a part you cannot see.)"
    )


#: What a stage's record of its reads is kept under in `stage_memory`: the lines
#: and the bytes its tool results gave it, and how often a read gave nothing new.
#: A compaction takes those results out of the conversation, so it forgets them.
WHAT_THE_CONVERSATION_WAS_GIVEN = ("read_spans", "read_digests", "repeated_reads")


def starts_a_conversation(messages: Any) -> bool:
    """Whether a model request holds no earlier reply or tool result: a conversation that has been given nothing yet."""
    return not any(getattr(m, "type", None) in ("ai", "tool") for m in (messages or ()))


#: What a stage's reads are kept under to say what its last request showed the model.
WHAT_THE_REQUEST_SHOWED = "visible_tool_results"
#: Lines of a read compared against what the request showed, longest first.
LINES_CHECKED_FOR_SIGHT = 3


def note_what_the_request_shows(messages: Any) -> None:
    """Keep the text of every tool result the model is about to be sent, for the stage's next read.

    The read guard counts what the stage was *given*. Measured on two Java runs' testing stages, 172 of 207 reads
    of a file read earlier came when that earlier text was no longer in the request (summarised away every few
    calls), and the guard still said "you have already read this" about text the model could not see. A record of
    what is in the request lets the guard tell the two apart. Recorded on every model call, in place: no message of
    the conversation is touched, so the request's cached opening is unchanged.
    """
    from app.agents.stage_memory import store

    shown = store(WHAT_THE_REQUEST_SHOWED, {})
    if messages is None:
        return
    shown["text"] = "\n".join(
        str(getattr(m, "content", "")) for m in messages if getattr(m, "type", None) == "tool"
    )


def _the_text_is_in_view(content: str) -> bool | None:
    """Whether the lines of `content` are among the tool results of the stage's last request; None when unknown."""
    from app.agents.stage_memory import store

    shown = store(WHAT_THE_REQUEST_SHOWED, {}).get("text")
    if shown is None:
        return None
    lines = sorted({line.strip() for line in content.splitlines() if line.strip()}, key=len, reverse=True)
    if not lines:
        return None
    return all(line in shown for line in lines[:LINES_CHECKED_FOR_SIGHT])


def build_fresh_conversation_middleware() -> Any:
    """Middleware that forgets what the stage's reads gave when a new conversation of the stage begins.

    The record of what a stage was given is the stage's, but a stage can start over on a fresh conversation - after a
    structured answer that failed, a restart, a deploy - and that conversation holds none of it. Measured on one C#
    technical lead: nine fresh conversations in 33 calls, and a conversation carrying one message was refused a read
    as "already read in this stage". A compaction forgets the record for the same reason (`compaction.py`).
    """
    from langchain.agents.middleware import AgentMiddleware

    class FreshConversationMiddleware(AgentMiddleware):
        name = "FreshConversationMiddleware"

        def wrap_model_call(self, request: Any, handler: Any) -> Any:
            try:
                if starts_a_conversation(getattr(request, "messages", None)):
                    from app.agents.stage_memory import forget

                    forget(*WHAT_THE_CONVERSATION_WAS_GIVEN)
                note_what_the_request_shows(getattr(request, "messages", None))
            except Exception:  # noqa: BLE001 - the call is made either way
                pass
            return handler(request)

    return FreshConversationMiddleware()


#: The most files read looking for where a name read as a path is defined.
_MOST_FILES_SEARCHED_FOR_A_DEFINITION = 600
#: The files a test or function can be defined in.
_SOURCE_SUFFIXES = frozenset({".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java", ".kt",
                              ".cs", ".rb", ".php", ".swift", ".scala"})


class _NoticingRepeats:
    """Say when a file comes back byte-identical to the last time it was read.

    Measured on one run's `specialist_backend_1`: 39 tool calls, 17 of
    them the same `read_file` of `app.js` at the same range, in runs of six,
    five and four, two to three seconds apart, with no write between them.
    That is 16 model turns spent re-reading 400 lines the model already had.

    Keyed on the CONTENT, not on whether a write happened. A specialist that
    edits a file and reads it back gets different bytes and no note, which is
    the case that makes write-tracking necessary everywhere else; here the
    bytes answer the question directly.

    The content is always returned. A note that withheld it would strand a
    model that had genuinely lost the text - and while compaction is not
    firing on these stages today (it triggers at 70,200 tokens and the largest
    stage of one run carried about 22,600), a fix whose failure mode is
    "the agent cannot get its file back" is not worth the tokens it saves.

    The note is delivered in the result the model just asked for, which is
    where correction has been shown to work on this pipeline: the "there is a
    file of that name at ..." hint changed behaviour on the very next call,
    while the same guidance in a brief changed nothing.
    """

    def _file_identity(self, file_path: str) -> str:
        """Size and mtime, which change when the file does.

        Cheap, and unlike a digest of the returned slice it is the same for
        every range of one unchanged file - which is the whole point.
        """
        try:
            stat = self._resolve_path(file_path).stat()
        except Exception:  # noqa: BLE001 - an unreadable stat is not a change
            return ""
        return f"{stat.st_size}:{stat.st_mtime_ns}"

    def _note_if_already_seen(
        self, path: str, digest: str, first: int, last: int, text: str = ""
    ) -> str:
        """Whether this stage has already been served these exact lines.

        Finding 59 caught a byte-identical call. This catches the same waste
        wearing different arguments. Measured on one run's
        `specialist_ui_ux_0`, reading a 984-line `index.html` that had not
        changed since it was written:

            offset=  0 limit=100   100 new lines
            offset=310 limit= 80    80 new
            offset=320 limit=100    30 new,  70 already read
            offset=320 limit= 50     0 new,  50 already read
            offset=320 limit=100     0 new, 100 already read   <- 20 min later

        Five reads, 220 line-reads of already-seen content against 210 distinct
        lines: more than half the reading was re-reading, and two reads returned
        nothing new at all. On this model a turn costs minutes.

        Keyed on the FILE's identity (size and mtime), never on the returned
        slice. Digesting the slice was the first version and it could never
        work: two different ranges of one unchanged file produce two different
        digests, so the file never looked unchanged and the check never fired -
        on exactly the overlapping reads it was written for. Caught by running
        it against the recorded sequence above.

        A write changes size or mtime, so a specialist that edits and reads
        back is never told anything.
        """
        from app.agents.stage_memory import store

        own = getattr(self, "_read_spans", None)
        if own is None:
            own = {}
            self._read_spans = own  # noqa: SLF001 - own attribute
        seen = store("read_spans", own)
        # Three elements since the withholding rung was added; entries written
        # by the two-element version still unpack.
        entry = seen.get(path, (None, set(), 0))
        previous_digest, covered, nothing_new = (*entry, 0)[:3]
        if previous_digest != digest:
            seen[path] = (digest, set(range(first, last + 1)), 0)
            return ""
        wanted = set(range(first, last + 1))
        fresh = wanted - covered
        covered |= wanted
        if fresh:
            # Bounded: a file large enough for this to matter is already paged.
            seen[path] = (digest, covered if len(covered) < 100_000 else set(), 0)
            return ""
        nothing_new += 1
        seen[path] = (digest, covered if len(covered) < 100_000 else set(), nothing_new)
        self._count_a_repeated_read()
        if nothing_new >= READS_BEFORE_WITHHOLDING:
            # The same rung the byte-identical ladder reaches, on the same
            # count, because they are the same waste. Measured on one run's
            # `specialist_ui_ux_0`, reading a 391-line `app.js` it had just
            # written:
            #
            #   reads  2-11  whole file      withheld from the 4th   1,111 bytes
            #   read     12  limit=120       3,483 bytes returned in full
            #   reads 12-14  limit=120       withheld on the 3rd
            #   read     15  limit=100       2,897 bytes returned in full
            #   reads 15-17  limit=100       withheld on the 3rd
            #
            # Narrowing the window reset the digest counter and the file came
            # back whole, twice, after ten withholdings - about 19,000
            # characters of lines the stage had already been given. Those six
            # calls are what carried it to the edge of its model-call budget.
            #
            # This rung knows they were not new: it is the check that printed
            # "you have already read lines 1-120" on reads 12 and 13 and
            # returned the bytes anyway.
            self._withheld = True  # noqa: SLF001 - own attribute, read by `read`
            return (
                f"[Lines {first}-{last} are ones this stage has already been "
                f"given, and the file has not changed since. This is the "
                f"{_times(nothing_new)} read of it that returned nothing new, so the "
                "content is not repeated here - scroll back to any earlier "
                "result. A narrower or wider window of the same lines is still "
                "the same lines; if there is a part you have not seen, ask for "
                "a range outside what you have read. Otherwise use what you "
                "have and move on.]"
                + _an_anchor_to_what_was_withheld(text)
                + self._the_way_out()
            )
        return (
            f"\n\n[You have already read lines {first}-{last} of this file in "
            "this stage, and it has not changed since. This returned nothing "
            "you did not already have.]"
            + self._the_way_out()
        )

    def _not_written_yet(self, wanted: str) -> str:
        """Say that nothing is there yet, when nothing of that name is anywhere.

        The two hints above say where a path really is, or what the project is
        really called. Neither fires for the commonest case of all: the name is
        right and nothing has been written there yet. Measured on one run: its
        `scrum_master` listed `/`, got `.gitignore` and `docs/`, and listed
        `/task-manager` - this run's own project directory, pinned and correct,
        and empty because no stage had written a file - to a bare
        "path_not_found". Two more stages did the same.
        """
        root = getattr(self, "cwd", None)
        segments = [part for part in str(wanted).strip("/").split("/") if part]
        if not root or not segments or "." in segments[-1]:
            return ""
        try:
            from app.tools.repository import pinned_project_directory

            pinned = pinned_project_directory(Path(root))
        except Exception:  # noqa: BLE001 - a hint must never fail the call
            pinned = None
        # The deepest part of the path that is there. Asked for
        # `/task-manager/e2e`, one run was told that `/task-manager` - which
        # held nine files - "has no file written into it yet": the project was
        # judged by its name alone, not by whether it existed.
        present = 0
        for depth in range(1, len(segments)):
            if (Path(root) / Path(*segments[:depth])).is_dir():
                present = depth
            else:
                break
        if present:
            there = "/" + "/".join(segments[:present])
            return (
                f" '{there}' exists, but nothing has been written under "
                f"'{'/'.join(segments[present:])}' in it yet. A directory is created by "
                "the first file written under it."
            )
        if pinned and segments[0] == pinned:
            return (
                f" '/{pinned}' is this run's project directory, and no stage has "
                "written a file into it yet, so it does not exist. It is created by "
                "the first file written under it."
            )
        return (
            f" Nothing named '{segments[-1]}' exists anywhere in the workspace yet. "
            "A directory is created by the first file written under it."
        )

    def _the_file_that_defines_it(self, wanted: str) -> str:
        """Name the file that defines a test or function, when its name was read as a path.

        Measured on one hosted run: an acceptance author read
        `tasks-api/acceptance/test_ac9_signup_missing_username` six times - a test's name from a failure report taken
        for a file - and was told six times that no such file exists. Only for a last segment that is an identifier
        with no extension; the definition is looked for with the keywords most languages declare one with.
        """
        root = getattr(self, "cwd", None)
        name = Path(str(wanted).strip()).name
        if not root or not re.fullmatch(r"[A-Za-z_]\w{3,}", name or ""):
            return ""
        defines = re.compile(
            rf"(?:\bdef|\bfunc|\bfn|\bfunction|\bvoid|\bsub|\bTask|\btest|\bit|\bdescribe)\W{{1,12}}{re.escape(name)}\b"
        )
        try:
            for seen, path in enumerate(files_under(Path(root), NOT_SEARCHED_FOR_A_STAGE)):
                if seen >= _MOST_FILES_SEARCHED_FOR_A_DEFINITION:
                    break
                if path.suffix.lower() not in _SOURCE_SUFFIXES or path.stat().st_size > 400_000:
                    continue
                if defines.search(path.read_text(encoding="utf-8", errors="replace")):
                    relative = path.relative_to(Path(root)).as_posix()
                    return (f" '{name}' is not a file: it is a test or function defined in '{relative}'. "
                            f"Read '{relative}' and find it there.")
        except Exception:  # noqa: BLE001 - a hint must never fail the call
            return ""
        return ""

    def _no_file_of_that_name(self, wanted: str) -> str:
        """Say that no file of this name exists anywhere, when none does.

        The read counterpart of `_not_written_yet`. One run's
        `specialist_documentation_2`, sent to write the README, read
        `README.md` first, got a bare "not found", and spent its next call on
        `ls` of the project to learn the same thing.
        """
        root = getattr(self, "cwd", None)
        name = Path(str(wanted).strip()).name
        if not root or not name:
            return ""
        try:
            if next(iter(files_under(Path(root), NOT_SEARCHED_FOR_A_STAGE, name)), None) is not None:
                return ""
        except Exception:  # noqa: BLE001 - a hint must never fail the call
            return ""
        return (
            f" No file named '{name}' exists anywhere in the workspace yet. If it "
            "is yours to write, writing it creates it."
        )

    def _the_project_is_called(self, wanted: str) -> str:
        """Name the project directory when an agent guesses at it and misses.

        This run has already committed to one and recorded it; the guess is
        the only part that is missing. Measured across six runs, 53 failed
        listings of a directory that never existed while the marker sat on
        disk the whole time - 16, 11, 8, 8, 5 and 5 per run.

        One run's ui specialist asked for `task-manager-ui` eleven times
        and `task-manager` - the real one - four. The digest already lists the
        files, and it guessed anyway; what changes this model's behaviour is
        being told at the point of failure, which is where the "there is a file
        of that name at ..." hint corrects a path on the very next call.

        Only for a guess that plausibly meant the project: a bare first segment
        with no extension. `ls /docs/nope` is not this.
        """
        root = getattr(self, "cwd", None)
        if not root:
            return ""
        segments = [part for part in str(wanted).strip("/").split("/") if part]
        if len(segments) != 1 or "." in segments[0]:
            return ""
        try:
            from app.tools.repository import pinned_project_directory

            pinned = pinned_project_directory(Path(root))
        except Exception:  # noqa: BLE001 - a hint must never fail the call
            return ""
        if not pinned or pinned == segments[0]:
            return ""
        return (
            f" This run's project directory is '{pinned}' - that is where the "
            "application lives, and it is recorded in the workspace. Use it "
            "rather than guessing another name."
        )

    def _note_if_it_failed_this_way_before(self, file_path: str, error: str) -> str:
        """Whether this stage has already been told exactly this, or "".

        `read_file` is deliberately outside the repeated-query middleware,
        because the read path here keeps a better record - keyed on the file's
        identity as well as its bytes. But that record is only kept for reads
        that succeed. A read that fails is not counted anywhere, so a stage can
        ask for a file that is not there as often as it likes and be told
        "not found" each time, in silence.

        Measured on one run's `specialist_backend_2`, asked to create
        `app.js`: two identical `read_file` calls for `/task-manager/app.js`,
        two identical `Error: File '/task-manager/app.js' not found`, no notice
        of any kind. `edit_artifact` has had this note since one run -
        "failed the same way the N previous times you ran it in this stage" -
        and a read deserves the same.

        Keyed on the path as the model spelled it and on the error text, so a
        different failure at the same path still reads as new information.
        """
        from app.agents.stage_memory import store

        own = getattr(self, "_failed_reads", None)
        if own is None:
            own = {}
            self._failed_reads = own  # noqa: SLF001 - own attribute
        seen = store("failed_reads", own)

        # Normalised: `/todo/app.js` and `todo/app.js` are the same miss, and
        # keying on the raw spelling gave each its own allowance. See
        # `the_same_place`.
        key = f"{the_same_place(str(file_path))}|{error}"
        count = seen.get(key, 0)
        seen[key] = count + 1
        if count < READ_FAILURES_BEFORE_SAYING_SO:
            return ""
        return (
            f" This read failed the same way the {count} previous "
            "time(s) you ran it in this stage. Nothing has created that file "
            "since, and running it again will fail again. Create it, or carry "
            "on without it."
        )

    def _the_part_it_covered(self, result: Any, content: str) -> str:
        """"lines A-B of N" when a read returned less than the file, else ""."""
        first = getattr(result, "start_line", None)
        last = getattr(result, "end_line", None)
        try:
            total = self._lines_in_the_file(result, content)
        except Exception:  # noqa: BLE001 - unknown size: claim nothing about it
            return ""
        if not first or not last or not total:
            return ""
        if first <= 1 and last >= total:
            return ""
        return f"lines {first}-{last} of {total}"

    def _note_if_repeated(self, file_path: str, text: str, window: str = "") -> str:
        """Whether this stage has already been handed these exact bytes.

        Keyed on what came back and which file it came from, not on the call
        that asked for it. The first version keyed on
        `file_path|args|kwargs`, which makes two requests that return the same
        bytes look unrelated, and the model does not repeat itself that
        tidily.

        Measured on one run's `specialist_ui_ux_0`, 54 reads of one
        `index.html`:

        - It alternated between `task-manager/index.html` (36 reads) and
          `/task-manager/index.html` (17). Same file, two keys, two
          independent counts, so each had to reach the threshold on its own.
        - It varied `offset` and `limit` around a file smaller than the
          window, so several different ranges returned byte-identical text
          under different keys. Five consecutive reads returned the same bytes
          and none of them was noticed.

        Across that run: 31 reads returned bytes the stage had already been
        given for an unchanged file, and the old key caught 12 of them.

        Two keys do the work. The file's identity - size and mtime, through
        the resolved path, so spelling cannot split it - decides whether this
        is still the same file, and a write moves it, which is what keeps a
        specialist that edits and reads back from ever being told anything.
        The content digest decides whether these particular bytes are new.

        The threshold is unchanged: one repeat is ordinary, the second is the
        one worth mentioning.
        """
        # Kept in `stage_memory`, not on this instance: the backend is rebuilt
        # with the agent on every approval resume, and a stage that writes a
        # file between two reads - which is what a working stage does - would
        # otherwise start counting again from zero every time. See
        # `app.agents.stage_memory`.
        from app.agents.stage_memory import store

        own = getattr(self, "_read_digests", None)
        if own is None:
            own = {}
            self._read_digests = own  # noqa: SLF001 - own attribute
        seen = store("read_digests", own)

        identity = self._file_identity(file_path)
        try:
            where = str(self._resolve_path(file_path))
        except Exception:  # noqa: BLE001 - fall back to what the model typed
            where = file_path
        if not identity:
            # Nothing to tell us whether the file changed, so treat every read
            # as a fresh one rather than risk saying "nothing has changed it"
            # about a file that just did.
            return ""

        digest = hashlib.sha1(text.encode("utf-8", "replace")).hexdigest()
        previous_identity, counts = seen.get(where, (None, {}))
        if previous_identity != identity:
            counts = {}
        count = counts.get(digest, 0)
        counts[digest] = count + 1
        seen[where] = (identity, counts)
        if count >= REPEATS_BEFORE_SAYING_SO:
            self._count_a_repeated_read()
        if window and count >= WINDOWED_REPEATS_BEFORE_POINTING:
            # A window of an unchanged file, asked for again: the lines are in
            # the conversation already, so the bytes are not sent a second time
            # (Initiative AQ step 3). A whole file waits for the rungs below.
            self._withheld = True  # noqa: SLF001 - own attribute, read by `read`
            return (
                f"[Unchanged: this file {READ_WITHHELD_MARKER} before in this stage - {window} - "
                "and has not changed since, so those lines are in your context above. If you "
                "need lines you have not seen, ask for a range outside them. Otherwise use "
                "what you have and move on.]"
                + _an_anchor_to_what_was_withheld(text)
                + self._the_way_out()
            )
        if count >= READS_BEFORE_WITHHOLDING:
            self._withheld = True  # noqa: SLF001 - own attribute, read by `read`
            return (
                f"[This file {READ_WITHHELD_MARKER} {count} times in "
                "this stage and has not changed once. The content is not "
                "repeated here, because you already have it - scroll back to "
                "any of those results. If you need a part of it you have not "
                "seen, ask for a different line range. Otherwise use what you "
                "have and move on.]"
                + _an_anchor_to_what_was_withheld(text)
                + self._the_way_out()
            )
        if count >= REPEATS_BEFORE_SAYING_SO:
            # "This is the whole file" only when it is. `window` names the
            # lines this read covered when that is less than the file: one
            # run's `architecture_review` read lines 1-120 of a 423-line
            # specification a fifth time and was told a different range would
            # not help because this was the whole file.
            rest = (
                f"These are {window}; if you need a part you have not seen, ask "
                "for a range outside the lines you have read. Otherwise use "
                "what you have and move on.]"
                if window
                else "Asking for a different range of it will not help - this "
                "is the whole file. Use what you have and move on.]"
            )
            return (
                f"\n\n[These are the same bytes this file gave you {count} "
                "previous times in this stage, and it has not changed since. "
                + rest
                + self._the_way_out()
            )
        return ""

    def _forget_what_this_file_gave(self, file_path: str) -> None:
        """Drop this file's byte counts and served lines; the stage-wide tally of repeats stays."""
        from app.agents.stage_memory import store

        try:
            where = str(self._resolve_path(file_path))
        except Exception:  # noqa: BLE001 - the key the model typed is the fallback
            where = file_path
        store("read_digests", getattr(self, "_read_digests", {})).pop(where, None)
        spans = store("read_spans", getattr(self, "_read_spans", {}))
        for key in [k for k in spans if str(k).lstrip("/") == str(file_path).lstrip("/")]:
            spans.pop(key, None)

    def _the_repeated_read_tally(self) -> dict:
        """This stage's count of reads that returned nothing new.

        In `stage_memory`, not on `self`, because the two rungs above the
        withholding one claim to measure the stage - "the {n}th time this stage
        has asked for content it already has" - and a plain attribute measures
        this backend object instead. The digest maps beside this already go
        through `store` for exactly that reason.

        Measured on one run: 110 reads had their content withheld and the
        two rungs above it fired zero times. Every one of those 110 calls
        `_the_way_out`, which returns text once the tally reaches
        `REPEATED_READS_BEFORE_NAMING_THE_EXIT` (6). `specialist_testing_2`
        alone read one `package.json` fifteen times and was withheld thirteen
        of them. A tally that survived those thirteen would have passed 6 and
        then 12; it never passed 5, so it was being reset under them and both
        upper rungs were unreachable in practice.

        `store` returns the fallback dict when there is no stage to key on, so
        outside a graph run the behaviour is what it was.
        """
        from app.agents.stage_memory import store

        own = getattr(self, "_repeated_read_tally", None)
        if own is None:
            own = {}
            self._repeated_read_tally = own  # noqa: SLF001 - own attribute
        return store("repeated_reads", own)

    def _count_a_repeated_read(self) -> int:
        """Add one to this stage's tally and return the new total."""
        tally = self._the_repeated_read_tally()
        tally["count"] = tally.get("count", 0) + 1
        # Diagnostic, not a guard. Two attempts at making this tally per stage -
        # 6bdbba1 and c6125b1 - both shipped and changed nothing: one run
        # still reported one interleaved sequence, 12 to 17, across three
        # concurrent specialists while the sequential `test_round_0` after them
        # restarted at 12. The remaining question is what key the count is
        # actually landing under, and whether two workers share a dict or a key.
        # Inference has been wrong twice here, so this records the answer instead.
        if logger.isEnabledFor(logging.INFO):
            from app.agents.stage_memory import current_stage_key

            logger.info(
                "repeated-read tally %d under key %r in backend %s",
                tally["count"], current_stage_key(), hex(id(self)),
            )
        return tally["count"]

    def _repeated_reads_so_far(self) -> int:
        return self._the_repeated_read_tally().get("count", 0)

    #: How many ranges one sentence names. A file read in a dozen scattered
    #: slices is described by the first few and a count.
    MOST_RANGES_NAMED = 4

    def _as_ranges(self, numbers: set[int]) -> list[tuple[int, int]]:
        """Consecutive line numbers collapsed into (first, last) pairs."""
        ordered = sorted(n for n in numbers if isinstance(n, int) and n > 0)
        spans: list[list[int]] = []
        for number in ordered:
            if spans and number == spans[-1][1] + 1:
                spans[-1][1] = number
            else:
                spans.append([number, number])
        return [(first, last) for first, last in spans]

    def _which_lines_are_left(self, path: str, total: int) -> str:
        """The lines this stage has and has not been given, or "".

        The refusal says "a range you have NOT read still works" and named
        neither the ranges already served nor the length of the file, so there
        was no way to choose one except by guessing - and a stage that guesses
        asks for the same range again.

        Measured on one run, whose `specialist_documentation_5` sent
        `offset=50 limit=50` against `task-manager/app.js` 28 times and was
        refused every time after the twelfth. The harness knew both halves: the
        served line numbers are in `read_spans` in stage memory, and the length
        is the file in front of it.

        Says nothing when it cannot work out either, because a sentence naming
        no range is worse than the general advice it would replace.
        """
        try:
            from app.agents.stage_memory import store

            own = getattr(self, "_read_spans", None) or {}
            seen = store("read_spans", own)
            entry = seen.get(path)
            if not entry:
                return ""
            covered = (*entry, 0)[1]
            if not isinstance(covered, set) or not covered:
                return ""
            read = self._as_ranges(covered)
            if not read:
                return ""
            unread = self._as_ranges(set(range(1, total + 1)) - covered) if total else []
        except Exception:  # noqa: BLE001 - a hint must never change a refusal
            return ""

        def describe(spans: list[tuple[int, int]]) -> str:
            shown = spans[: self.MOST_RANGES_NAMED]
            text = ", ".join(
                f"{first}-{last}" if first != last else str(first) for first, last in shown
            )
            if len(spans) > len(shown):
                text += f" and {len(spans) - len(shown)} more"
            return text

        if not unread:
            return (
                f" You have been given lines {describe(read)}, which is the whole "
                f"file ({total} lines). There is no range of it left to read."
            )
        return (
            f" You have been given lines {describe(read)} of {total}. The lines you "
            f"have NOT been given are {describe(unread)} - ask for those, or use "
            "`grep`."
        )

    def _remember_the_version_read(self, file_path: str) -> None:
        """Record the file this stage has now seen, for `edit_artifact`.

        `seen_content.remember` is how an edit whose `find` no longer matches
        can say the file changed after it was read, and only
        `read_repository_file` and the write tools called it. `read_file`, the
        read most stages use, did not, so a stage that read with it was always
        told "Could not find that text" and a nearest match. One run's
        `specialist_ui_ux_0` read `app.js` with `read_file`, a parallel stage
        edited it twice, and the edit was answered with a JSDoc block from the
        top of the file.

        The whole file, not the slice returned: the check compares whole-file
        digests, and a ranged read has seen the version the range came from.
        """
        try:
            from app.tools.seen_content import remember

            text = self._resolve_path(file_path).read_text(encoding="utf-8")
            remember(str(file_path), text)
        except Exception:  # noqa: BLE001 - bookkeeping must never fail a read
            return

    @staticmethod
    def _lines_in_the_file(result: object, content: str) -> int:
        """How long the file is, not how long the part of it just returned is.

        Both refusal sites passed `len(content.splitlines())`, which is the
        length of the requested window. For a ranged read those differ, and the
        refusal then contradicted itself. Measured on one run's `test_round_0`,
        refused `offset=241 limit=35` on a 271-line `index.html`:

            You have been given lines 1-271, which is the whole file (31 lines).

        The read result already carries the file's length as `total_lines`; the
        window is only the fallback for a backend that does not report it.
        """
        total = getattr(result, "total_lines", None)
        if isinstance(total, int) and total > 0:
            return total
        return len(content.splitlines())

    def _refuse_a_read_that_returns_nothing_new(
        self, file_path: str, total_lines: int = 0
    ) -> str:
        """Why this read failed, or "" while it should still succeed.

        The last rung of the ladder, and the first one that is not a notice.
        Reached only by a read that would return nothing this stage has not
        already been given, and only after the stage has ignored the exit
        notice for another six repeated reads - see
        `REPEATED_READS_BEFORE_REFUSING` for the measurement that says notices
        stop working long before this.
        """
        if self._repeated_reads_so_far() < REPEATED_READS_BEFORE_REFUSING:
            return ""
        return (
            f"{READ_REFUSED_MARKER} '{file_path}' again: this returns nothing you "
            f"have not already been given, and it is the "
            f"{_times(self._repeated_reads_so_far())} time this stage has asked for "
            f"content "
            "it already has. The file has not changed since you last saw it, "
            "so nothing here can tell you anything new.\n"
            "A range you have NOT read still works, and so does `grep` for "
            "something specific."
            + self._which_lines_are_left(str(file_path), total_lines)
            + " If you have what you need, return your structured response now. "
            "If something is stopping you, return it in `blockers` and say what "
            "you would need - a blocker is a complete answer and the workflow "
            "acts on it."
        )

    def _the_way_out(self) -> str:
        """Name the exit once a stage is circling over its whole file set.

        Both rungs above are about one file, and say what not to do. A stage
        cycling three files hits neither quickly, and neither ever says what
        it should do instead. This does, and only once the reading has stopped
        being research - see `REPEATED_READS_BEFORE_NAMING_THE_EXIT` for the
        run this was measured on and why it adds information rather than
        taking more away.
        """
        if self._repeated_reads_so_far() < REPEATED_READS_BEFORE_NAMING_THE_EXIT:
            return ""
        return (
            # Only what is true. It said "and written nothing between them", but
            # the tally counts unchanged content and is never reset by a write:
            # one run's `defect_fix_1_0` had written three files between the
            # reads it was told it had written nothing between.
            "\n\n[You have now re-read files this stage had already been given "
            f"{self._repeated_reads_so_far()} times, unchanged each time. "
            "Reading again cannot tell you anything new: nothing has changed "
            "these files since you last saw them. There are two ways out and "
            "both end this stage. If you have what you need, return your "
            "structured response now. If something is stopping you, return it "
            "in `blockers` and say what you would need - a blocker is a "
            "complete answer and the workflow acts on it.]"
        )


def _path_of(entry: Any) -> str:
    """The path an entry names, whatever shape the backend returned it in.

    Entries arrive as dicts (`{"path": ..., "is_dir": ...}`), as objects with a
    `.path`, or as bare strings depending on the call. Matching against the
    string form of the whole entry would work by accident and break on the
    first entry whose other fields happened to contain a directory name.
    """
    if isinstance(entry, dict):
        return str(entry.get("path", ""))
    return str(getattr(entry, "path", entry) or "")


def _is_hidden(entry: Any, under: str | None = "") -> bool:
    """Whether an entry lies in a directory agents are not shown.

    Only the part of its path below `under`, the directory the agent asked
    about, counts. An agent that names `node_modules` itself has a reason, as
    one that reads a file there does. One run's `test_round_1` listed its
    project's `node_modules` to see whether the install had happened, was told
    "No files found" because every entry was inside it, and installed again.
    """
    path = _path_of(entry).replace("\\", "/").strip("/")
    base = (under or "").replace("\\", "/").strip("/")
    if base and (path == base or path.startswith(base + "/")):
        path = path[len(base):]
    parts = [part for part in path.split("/") if part]
    # And the harness's momentary files, which exist only while it checks or
    # writes something (`repository.is_harness_momentary`), and its copies of
    # code passed on a command line, which it removes itself: listed, they were
    # deleted by hand - 31 calls in one stage (per-role audit 2026-11-20).
    return any(part in IGNORED_DIRECTORIES for part in parts) or bool(
        parts and (is_harness_momentary(parts[-1]) or is_command_line_code(parts[-1]))
    )


#: The note the read in progress on this thread held back, for
#: `held_read_note`. A thread, not a context variable: the tool runs in a copy
#: of the caller's context, so a context variable set inside the read would
#: never be seen by the middleware that called it. Agents here run
#: synchronously, one tool call per thread at a time.
_HELD = threading.local()


def held_read_note() -> str:
    """Take the note the last read on this thread held back, or ''.

    `read_file` numbers every line of the text the backend returns, starting at
    the first line asked for. A note written into that text was numbered too,
    and so pushed every real line two numbers down: measured on one run, a
    re-read of `lib/tasks.js` showed `export function deleteTask` as line 105
    when it was line 103, and the stage's `replace_lines` at the numbers it
    was shown was refused as "not what you expected" - four times. Over 25
    runs, 50 `replace_lines` calls were refused that way against 47 that
    succeeded. `app.agents.workspace_paths` puts the note ahead of the numbered
    text instead, where it still comes first.
    """
    note = getattr(_HELD, "note", "") or ""
    _HELD.note = ""
    return note


#: What the last search on this thread found out about its pattern, for `searched_note`: a thread, as `_HELD` is.
_SEARCHED = threading.local()

#: A character that makes a pattern a regular expression rather than plain text: an anchor, a wildcard, a class, a
#: group, a repeat or an escape.
_AN_EXPRESSION_S_CHARACTERS = re.compile(r"[\\^$.*+?()\[\]{}|]")

#: How long a search as a regular expression may walk the workspace before it answers with what it found.
_MOST_SECONDS_SEARCHING = 20


def searched_note() -> str:
    """Take what the last `grep` on this thread said about how it matched its pattern, or ''.

    Said with the result by the path middleware (`app.agents.workspace_paths`): the library formats the matches
    itself and has no place for a note on a search that found something.
    """
    note = getattr(_SEARCHED, "note", "") or ""
    _SEARCHED.note = ""
    return note


class WorkspaceBackend(_Suggesting, _NoticingRepeats, FilesystemBackend):
    """A `FilesystemBackend` that omits the run's own machinery from listings.

    Only the three tools that enumerate are filtered. `read` is deliberately
    untouched: an agent that names a path inside one of these directories has a
    reason, and a read that silently failed would be a worse surprise than a
    listing that is quiet about the cache.

    `hold_notes`: hold a note about the read back for `held_read_note` instead
    of writing it into the text. The agents' backend sets it, because its
    caller numbers the text; read directly, the note stays in the text.
    """

    def __init__(self, *args: Any, hold_notes: bool = False, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.hold_notes = hold_notes

    def _outlined_past_the_room(self, file_path: str, result: Any, content: str) -> str | None:
        """The file's outline in place of a whole read the request has no room for (`READS_SIZED_TO_THE_ROOM`).

        Not remembered as a version read: the stage was not given the text. See `app.agents.room_for_reads`.
        """
        try:
            from app.agents.room_for_reads import an_answer_in_place_of_the_whole

            return an_answer_in_place_of_the_whole(
                str(file_path), content, self._lines_in_the_file(result, content),
                lambda: self._resolve_path(file_path).read_text(encoding="utf-8"),
                root=str(self.cwd),
            )
        except Exception:  # noqa: BLE001 - the read as it is
            logger.debug("Could not size a whole read to the room", exc_info=True)
            return None

    def _binary_said(self, file_path: str) -> str:
        """For a file that holds no text, what it is and that no tool reads it (LF.1703); "" otherwise. Never raises."""
        try:
            from app.analysis.file_kinds import BINARY_SAID, holds_binary

            path = self._resolve_path(file_path)
            return f"'{file_path}' is {BINARY_SAID}." if path.is_file() and holds_binary(path) else ""
        except Exception:  # noqa: BLE001 - the error as the tool gave it
            return ""

    def read(self, file_path: str, *args: Any, **kwargs: Any) -> Any:
        _HELD.note = ""
        if not args and "limit" in kwargs:
            # A narrow window widened while the request has room (`READ_WINDOWS_SIZED_TO_THE_ROOM`, off until
            # measured): as asked outside such a read. See `app.agents.read_windows`.
            from app.agents.read_windows import the_limit_to_read

            kwargs["limit"] = the_limit_to_read(
                kwargs.get("offset", 0), kwargs["limit"],
                lambda: self._resolve_path(file_path).read_text(encoding="utf-8"),
            )
        try:
            result = super().read(file_path, *args, **kwargs)
        except ValueError as e:
            if "Path traversal" in str(e) or "outside root directory" in str(e):
                from deepagents.backends.filesystem import ReadResult
                return ReadResult(error=str(e))
            raise
        error = getattr(result, "error", None)
        if error:
            if "not found" not in error:
                binary = self._binary_said(file_path)
                return replace(result, error=binary) if binary else result
            # Before explaining where the file is: read it. The explanation was
            # already correct and already cost a model call to act on. See
            # `_the_one_path_it_meant` for what makes this unambiguous.
            instead = self._the_one_path_it_meant(file_path)
            if instead:
                try:
                    corrected = super().read(instead, *args, **kwargs)
                except ValueError as e:
                    if "Path traversal" in str(e) or "outside root directory" in str(e):
                        from deepagents.backends.filesystem import ReadResult
                        corrected = ReadResult(error=str(e))
                    else:
                        raise
                if not getattr(corrected, "error", None):
                    return self.read(instead, *args, **kwargs)
            # What is in it, before where else it might be: a model that read
            # a directory asked what is in it, and "there is a directory of
            # that name at the path you gave" answers nothing.
            hint = (
                self._what_is_in_it(file_path)
                or self._where_this_stage_moved_it(file_path)
                or self._where_it_actually_is(file_path)
                or not_rendered_yet(str(file_path))
                or self._the_file_that_defines_it(file_path)
                or self._no_file_of_that_name(file_path)
            )
            # After the hint, not instead of it: where the file really is
            # answers the question, and this only adds that asking again will
            # not. A hint that never arrives is what makes the repeat happen.
            hint += self._note_if_it_failed_this_way_before(str(file_path), error)
            return replace(result, error=error + hint) if hint else result

        # The text lives in `file_data["content"]`, not on the result itself.
        # Reading the wrong attribute made this a silent no-op, which is the
        # quietest kind of broken: every test that asked "did it fail?" passed.
        data = getattr(result, "file_data", None)
        content = data.get("content") if isinstance(data, dict) else None
        if not isinstance(content, str):
            return result
        outlined = self._outlined_past_the_room(file_path, result, content)
        if outlined is not None:
            return replace(result, file_data={**data, "content": outlined})
        self._remember_the_version_read(file_path)
        if _the_text_is_in_view(content) is False:
            # Whatever the stage was given of this file earlier is no longer in front of the model (summarised or
            # cut away), so this is not a repeat to it: it gets the text, and the file's counts start again.
            self._forget_what_this_file_gave(file_path)
        self._withheld = False  # noqa: SLF001 - own attribute
        note = self._note_if_repeated(
            file_path, content, self._the_part_it_covered(result, content)
        )
        if self._withheld:
            refusal = self._refuse_a_read_that_returns_nothing_new(
                file_path, self._lines_in_the_file(result, content)
            )
            if refusal:
                return replace(result, error=refusal)
            # The bytes are replaced, not prefixed. Repeating them is the whole
            # cost this is here to stop.
            return replace(result, file_data={**data, "content": note})
        if not note:
            # Same waste, different arguments: a range this stage has already
            # been served of a file that has not changed since.
            first = getattr(result, "start_line", None)
            last = getattr(result, "end_line", None)
            if isinstance(first, int) and isinstance(last, int) and last >= first:
                note = self._note_if_already_seen(
                    str(file_path), self._file_identity(file_path), first, last, content
                )
                if self._withheld:
                    refusal = self._refuse_a_read_that_returns_nothing_new(
                        file_path, self._lines_in_the_file(result, content)
                    )
                    if refusal:
                        return replace(result, error=refusal)
                    # Same as the byte-identical rung above: the bytes are
                    # replaced, not prefixed.
                    return replace(result, file_data={**data, "content": note})
        if not note:
            return result
        # Ahead of the content, not after it. A file of any size puts an
        # appended note thousands of characters into the payload, and
        # one run's `technical_lead` read one 3,847-character
        # `milestone_plan.md` seven times with the notice firing from the
        # second read onward. Being told at the end of what you are reading is
        # not being told: the notice exists to change the *next* call, so it
        # belongs where the model starts.
        if self.hold_notes:
            # Ahead of the numbered text, not inside it - see `held_read_note`.
            _HELD.note = note.strip()
            return result
        return replace(result, file_data={**data, "content": note.strip() + "\n\n" + content})

    def ls(self, path: str) -> Any:
        path = path.strip()
        try:
            result = super().ls(path)
        except ValueError as e:
            if "Path traversal" in str(e) or "outside root directory" in str(e):
                from deepagents.backends.filesystem import LsResult
                return LsResult(error=str(e))
            raise
        error = getattr(result, "error", None)
        if error and "path_not_found" in error:
            hint = (
                self._where_it_actually_is(path)
                or self._the_project_is_called(path)
                or self._not_written_yet(path)
            )
            return replace(result, error=error + hint) if hint else result
        if error and "not_a_directory" in error:
            # The token stays: deepagents reads it as "this is a plain file".
            binary = self._binary_said(path)
            return replace(
                result,
                error=error + (f". {binary}" if binary else f". '{path}' is a file, so it exists; read_file "
                               "reads it, and ls lists the directory that holds it."),
            )
        entries = getattr(result, "entries", None)
        if not entries:
            return result
        shown = self._shown(entries, path)
        if len(shown) > MOST_ENTRIES_SHOWN:
            # `ls` has no field that says a listing is partial, so the last
            # entry says it, where the list is read.
            more = len(shown) - MOST_ENTRIES_SHOWN
            shown = [*shown[:MOST_ENTRIES_SHOWN], {"path": THE_REST_NOT_LISTED.format(more=more), "is_dir": False}]
        return replace(result, entries=shown)

    def _shown(self, entries: Any, under: str | None) -> list[Any]:
        """The entries an agent is shown: none inside an installed or harness folder it did not name, by the folder's
        name or by what it holds (`holds_installs`: an environment made under any name)."""
        installs: dict[Path, bool] = {}
        root = Path(getattr(self, "cwd", None) or "/")
        asked = Path(str(under or "").strip("/"))

        def installed(entry: Any) -> bool:
            path = Path(_path_of(entry).replace("\\", "/").strip("/"))
            for folder in (path, *path.parents):
                if folder in (Path("."), asked):
                    return False
                if folder not in installs:
                    installs[folder] = holds_installs(root / folder)
                if installs[folder]:
                    return True
            return False

        return [entry for entry in entries if not _is_hidden(entry, under) and not installed(entry)]

    def glob(self, pattern: str, path: str | None = None) -> Any:
        try:
            result = super().glob(pattern, path)
        except ValueError as e:
            if "Path traversal" in str(e) or "outside root directory" in str(e):
                from deepagents.backends.filesystem import GlobResult
                return GlobResult(error=str(e))
            raise
        matches = getattr(result, "matches", None)
        if not matches:
            return result
        shown = self._shown(matches, path)
        if len(shown) > MOST_ENTRIES_SHOWN:
            # deepagents' own note for a partial glob: narrow the pattern or the path.
            return replace(result, matches=shown[:MOST_ENTRIES_SHOWN], truncated=True, truncation_reason="budget")
        return replace(result, matches=shown)

    def grep(self, *args: Any, **kwargs: Any) -> Any:
        try:
            result = super().grep(*args, **kwargs)
        except ValueError as e:
            if "Path traversal" in str(e) or "outside root directory" in str(e):
                from deepagents.backends.filesystem import GrepResult
                return GrepResult(error=str(e))
            raise
        _SEARCHED.note = ""
        matches = getattr(result, "matches", None)
        # The whole pattern as an expression before its `|` sides as plain text: split first, a plain side that
        # matched hid a side written as an expression (`create_note|^class `), with no note (LF.2032).
        if not matches and not getattr(result, "error", None):
            result = self._as_an_expression(result, *args, **kwargs)
            matches = getattr(result, "matches", None)
        if not matches and not getattr(result, "error", None):
            result = self._each_alternative(result, *args, **kwargs)
            matches = getattr(result, "matches", None)
        if not matches:
            return result
        under = kwargs.get("path", args[1] if len(args) > 1 else None)
        shown = self._shown(matches, under)
        if kwargs.get("max_count") is None and len(shown) > MOST_ENTRIES_SHOWN:
            # A count the agent asked for is its own; without one, deepagents'
            # note for a partial search says to narrow it or raise `max_count`.
            return replace(result, matches=shown[:MOST_ENTRIES_SHOWN], truncated=True)
        return replace(result, matches=shown)

    def _each_alternative(self, result: Any, *args: Any, **kwargs: Any) -> Any:
        """A literal miss on `a|b|c`, searched as `a`, `b` and `c` instead.

        `grep` here is literal, and a pattern with `|` in it is almost always
        an alternation the model meant as a regex. The miss came back with
        "run a separate search per alternative", and the model sent the same
        alternation again: one run's `test_round_0` sent
        `editBtn|edit-btn|editing` and `taskList.addEventListener|deleteBtn|editBtn`
        and their like a dozen times, each answered "No matches found".

        Only after the literal search, and the whole pattern as a regular
        expression, found nothing - so a pattern that really contains `|` still
        matches itself first, and this is left for a pattern that is not a valid
        expression or whose sides carry spaces round the `|`; never for `||`,
        which is code, not alternation. The result says it matched by side.
        """
        pattern = kwargs.get("pattern", args[0] if args else None)
        if not isinstance(pattern, str) or "|" not in pattern or "||" in pattern:
            return result
        alternatives = [part.strip() for part in pattern.split("|") if part.strip()]
        if len(alternatives) < 2:
            return result
        rest = args[1:]
        options = {key: value for key, value in kwargs.items() if key != "pattern"}
        found: list[Any] = []
        seen: set[str] = set()
        for alternative in alternatives:
            try:
                each = super().grep(alternative, *rest, **options)
            except Exception:  # noqa: BLE001 - the literal answer still stands
                return result
            for match in getattr(each, "matches", None) or []:
                key = repr(sorted(match.items())) if isinstance(match, dict) else repr(match)
                if key not in seen:
                    seen.add(key)
                    found.append(match)
        if not found:
            return result
        _SEARCHED.note = (f"No line holds `{pattern}` as plain text, or matches it as a regular expression; these "
                          "lines hold one side of its `|` as plain text.")
        return replace(result, matches=found)

    def _as_an_expression(self, result: Any, *args: Any, **kwargs: Any) -> Any:
        """A plain-text miss on a pattern written as a regular expression, matched as one (TR.5, LF.1521).

        The search is literal, and a model writes `^## `, `^async fn list_` or `import.*from.*Page` meaning an
        expression. Measured over 26 runs: 31 of 69 such patterns found nothing (45%), against 15 of 74 plain ones,
        and one architecture review asked `^## ` of its specification seven times, each answered "No matches found".

        Only after the plain-text search found nothing, so plain text behaves as before; ahead of each side of a
        `|` as plain text, so an expression's side is not hidden by a plain side that matched (LF.2032). The result
        says which way it matched (`searched_note`). A pattern that is not a valid expression, such as `a.b(`, or
        one that matches an empty string and so every line, such as `x || y`, stays a plain-text search and the
        note says so.
        """
        pattern = kwargs.get("pattern", args[0] if args else None)
        if not isinstance(pattern, str) or not _AN_EXPRESSION_S_CHARACTERS.search(pattern):
            return result
        try:
            expression = re.compile(pattern)
        except re.error as error:
            _SEARCHED.note = (
                f"No line holds `{pattern}` as plain text, and as a regular expression it is not valid ({error}), "
                "so it was searched as plain text only."
            )
            return result
        if expression.search("") is not None:
            # `x || y` compiles with an empty side, and an empty match is on every line (LF.2032).
            _SEARCHED.note = (
                f"No line holds `{pattern}` as plain text. As a regular expression it matches an empty string, so "
                "every line, and it was searched as plain text only."
            )
            return result
        path = kwargs.get("path", args[1] if len(args) > 1 else None)
        glob = kwargs.get("glob", args[2] if len(args) > 2 else None)
        most = kwargs.get("max_count")
        try:
            found, cut = self._lines_matching(expression, path, glob, most)
        except Exception:  # noqa: BLE001 - the plain-text answer still stands
            logger.debug("Could not search as a regular expression", exc_info=True)
            return result
        if not found:
            _SEARCHED.note = f"No line matches `{pattern}`, searched as plain text and as a regular expression."
            return result
        _SEARCHED.note = (
            f"No line holds `{pattern}` as plain text; these lines match it as a regular expression."
        )
        return replace(result, matches=found, truncated=cut or getattr(result, "truncated", False))

    def _lines_matching(
        self, expression: re.Pattern[str], path: str | None, glob: str | None, most: int | None,
    ) -> tuple[list[dict[str, Any]], bool]:
        """Every line under `path` that `expression` matches, as the library's matches, and whether the search was cut."""
        from deepagents.backends.utils import compile_grep_include_glob

        base = self._resolve_path(path or ".")
        if not base.exists():
            return [], False
        root = base if base.is_dir() else base.parent
        files = [base] if base.is_file() else files_under(base, IGNORED_DIRECTORIES)
        wanted = compile_grep_include_glob(glob) if glob else None
        deadline = time.monotonic() + _MOST_SECONDS_SEARCHING
        found: list[dict[str, Any]] = []
        for file in files:
            if time.monotonic() > deadline:
                return found, True
            if wanted is not None and not wanted(file.relative_to(root).as_posix()):
                continue
            try:
                if not file.is_file() or file.stat().st_size > self.max_file_size_bytes:
                    continue
                shown = self._to_virtual_path(file) if self.virtual_mode else str(file)
                with file.open(encoding="utf-8", errors="strict") as handle:
                    for number, line in enumerate(handle, 1):
                        if not expression.search(line):
                            continue
                        if len(found) >= (most if most is not None else MOST_ENTRIES_SHOWN + 1):
                            return found, True
                        found.append({"path": shown, "line": number, "text": line.rstrip("\n")})
            except (OSError, UnicodeDecodeError, ValueError):
                continue
        return found, False


    def write(self, file_path: str, *args: Any, **kwargs: Any) -> Any:
        try:
            return super().write(file_path, *args, **kwargs)
        except ValueError as e:
            if "Path traversal" in str(e) or "outside root directory" in str(e):
                from deepagents.backends.filesystem import WriteResult
                return WriteResult(path=file_path, error=str(e))
            raise

    def edit(self, file_path: str, *args: Any, **kwargs: Any) -> Any:
        try:
            return super().edit(file_path, *args, **kwargs)
        except ValueError as e:
            if "Path traversal" in str(e) or "outside root directory" in str(e):
                from deepagents.backends.filesystem import EditResult
                return EditResult(path=file_path, error=str(e))
            raise

    def delete(self, file_path: str, *args: Any, **kwargs: Any) -> Any:
        try:
            return super().delete(file_path, *args, **kwargs)
        except ValueError as e:
            if "Path traversal" in str(e) or "outside root directory" in str(e):
                from deepagents.backends.filesystem import DeleteResult
                return DeleteResult(path=file_path, error=str(e))
            raise


__all__ = ["WorkspaceBackend", "held_read_note", "searched_note"]
