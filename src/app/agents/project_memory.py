"""The project held in memory and handed to a stage, instead of read call by call.

Measured on one run: 204 `read_file` calls, 55 listings and 37 searches,
most of them a stage finding again what an earlier one had read - the
specification, the sprint plan, the product's own files. Each is a model turn
carrying the whole conversation, and for a local model one in ten was
malformed. The harness already holds every one of those files.

So a stage is handed them at its start: the workflow's documents first - the
specification, the sprint plan, the acceptance criteria, the intake, the stack
- then the project's files, the ones its request names first, product before
tests, up to a share of its model's window (`MEMORY_SHARE`). What does not
fit is named, to be read when needed.

Always current. Each file is kept with its modification time and size, and
both are checked on every use: a file changed by a write tool, by a command a
stage ran, or by the harness is read again before it is handed on; one that
was deleted is dropped. Nothing has to remember to update it.

A read of a file the memory already handed over, unchanged, is answered with
a pointer to it rather than the same text a second time.
"""

from __future__ import annotations

import difflib
import logging
import os
import re
import threading
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence

from app.switches import BUILT, declare_switch

logger = logging.getLogger(__name__)

#: How a read of a file the memory holds is answered; `settled_answer` counts it.
HELD_POINTER = "is in the project memory at the start of this conversation"

#: A window of a held file this many lines or fewer is read from the file: the
#: memory holds its text without line numbers, and a line an error names cannot
#: be found in it. Measured on one run: a testing stage was told "line 146" by a
#: SyntaxError, asked for lines 135-195, was pointed at the memory, and spent
#: three attempts of forty calls without making its fix.
MOST_WINDOW_LINES = 80
#: Said in a pointer, so the way to the numbered lines is known.
NUMBERED_LINES = (
    f"If you need its line numbers - for a line an error names - read just those lines with `offset` and "
    f"`limit`, up to {MOST_WINDOW_LINES} of them: those are read from the file. "
)

#: The last sentence of a pointer: a second one ends the stage's reading (Initiative BC).
POINTER_ENDS_READING = (
    "A second read the memory answers ends reading for this stage: make your change or give your answer."
)

#: The share of a model's window the memory may take.
MEMORY_SHARE = 0.3
#: The most it takes on any model, in characters.
MOST_CHARACTERS = 240_000
#: A file larger than this is named, not handed over.
LARGEST_FILE_CHARACTERS = 60_000
#: Characters per token, as the context budget counts them.
CHARS_PER_TOKEN = 3

#: The workflow's documents, most useful first; any other is after these.
DOCUMENT_ORDER = (
    "docs/technical_specification.md", "docs/sprint_plan.md", "docs/acceptance_criteria.md",
    "docs/acceptance_tests.md", "docs/milestone_plan.md", "docs/product_intake.md",
    "docs/technology_stack.md",
)
#: Documents that are records of the run rather than inputs to its work.
_RECORDS = re.compile(r"^docs/(?:decision_log|.*_summary|stage_summaries/|architecture_review|tools_and_models)")
_TEXT_SUFFIXES = (
    ".md", ".txt", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".env.example", ".sh",
    ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts", ".py", ".go", ".rs", ".java", ".kt", ".cs",
    ".rb", ".php", ".swift", ".html", ".css", ".scss", ".vue", ".svelte", ".sql", ".graphql",
)
#: Build and configuration files known by their suffix or whole name. The
#: snapshot showed them; with it gone under the memory (LF.188), a Go, Java,
#: .NET, Ruby or PHP project's `go.mod`, `pom.xml`, `.csproj`, `Gemfile` or
#: `phpunit.xml` was neither held nor named as left out.
_BUILD_SUFFIXES = (".xml", ".properties", ".csproj", ".fsproj", ".sln", ".ru", ".gradle", ".kts", ".mod", ".lock.json")
_BUILD_NAMES = {"Gemfile", "Rakefile", "artisan", "Dockerfile", "Makefile", "Procfile", "Pipfile", "go.work"}
_SKIPPED_NAMES = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "Cargo.lock", "go.sum", "Gemfile.lock",
                  "composer.lock", "packages.lock.json"}

#: A test runner's or coverage tool's report, by its usual name: `test-results.xml`, `test-results-s3.xml`, `junit.xml`,
#: `junit-api.xml`, `TEST-app.ItemTest.xml` (PA.12). Measured on a medium run: reports written beside the product (not
#: in `test-results/`, which is skipped) were held whole in a stage's memory, each run's results as if they were code.
_RUNNER_REPORT_NAME = re.compile(r"^(?:test[-_]?results?|junit|TEST-)[^/]*\.xml$|[-_.]junit\.xml$", re.I)
#: The same by what it holds, whatever its name: a JUnit-style or coverage document's root element.
_RUNNER_REPORT_ROOT = re.compile(
    r"^\s*(?:<\?xml[^>]*\?>\s*)?(?:(?:<!--.*?-->|<!DOCTYPE[^>]*>)\s*)*<(?:testsuites|testsuite|testrun|coverage)\b",
    re.S)


def is_a_runner_report(path: str, text: str = "") -> bool:
    """Whether `path` (with its `text`, when read) is what a test runner or coverage tool wrote: output of a run, never
    an input to the work, so no stage's memory holds it."""
    name = str(path).rsplit("/", 1)[-1]
    if _RUNNER_REPORT_NAME.search(name):
        return True
    return name.lower().endswith(".xml") and bool(_RUNNER_REPORT_ROOT.match(text[:2_000]))


_LOCK = threading.Lock()
#: (root, relative path) -> (modification time, size, content).
_FILES: dict[tuple[str, str], tuple[int, int, str]] = {}
#: root -> how many readings of it (`current`) found a file new or changed; 0 at its first reading.
_CHANGES_SEEN: dict[str, int] = {}
#: (root, relative path) -> the reading that first found its present text (`changed_when`); 0 for the first one.
_CHANGED: dict[tuple[str, str], int] = {}


def _ignored(parts: tuple[str, ...]) -> bool:
    from app.tools.repository import IGNORED_DIRECTORIES

    return any(part in IGNORED_DIRECTORIES or part in (".harness", ".agent-home", "test-results")
               or part.endswith((".egg-info", ".dist-info")) for part in parts)


#: Code the harness saved from a command line (`agent_toolkit`): it stays in the transcript, in the call that ran it.
_A_COMMAND_LINE_S_CODE = re.compile(r"^tmp-inline-[0-9a-f]{8}\.\w+$")


def _candidates(root: Path) -> list[str]:
    from app.analysis.integration_checks import _HARNESS_BOOKKEEPING
    from app.stacks.languages import is_installed

    found: list[str] = []
    for folder, directories, files in os.walk(root):
        relative_folder = Path(folder).relative_to(root)
        directories[:] = [d for d in directories
                          if not _ignored((*relative_folder.parts, d)) and not is_installed(folder, d, files)]
        for name in files:
            if (name in _SKIPPED_NAMES or name in _HARNESS_BOOKKEEPING or name.startswith(".project-")
                    or _A_COMMAND_LINE_S_CODE.match(name) or is_a_runner_report(name)) or not (
                name.endswith(_TEXT_SUFFIXES) or name.endswith(_BUILD_SUFFIXES) or name in _BUILD_NAMES
            ):
                continue
            found.append((relative_folder / name).as_posix())
    return found


def current(repo_root: str | Path) -> dict[str, str]:
    """Every text file of the workspace as it is now, by workspace-relative path."""
    root = Path(repo_root)
    if not root.is_dir():
        return {}
    key = str(root.resolve())
    files: dict[str, str] = {}
    present = set()
    with _LOCK:
        # What stands at the first reading is of one age, whatever its times on disk say (`changed_when`).
        this_reading = _CHANGES_SEEN[key] + 1 if key in _CHANGES_SEEN else 0
    for relative in _candidates(root):
        path = root / relative
        try:
            stat = path.stat()
        except OSError:
            continue
        present.add(relative)
        with _LOCK:
            held = _FILES.get((key, relative))
        if held and held[0] == stat.st_mtime_ns and held[1] == stat.st_size:
            files[relative] = held[2]
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if is_a_runner_report(relative, text):
            present.discard(relative)
            continue
        with _LOCK:
            before = _FILES.get((key, relative))
            if before is None or before[2] != text:
                _CHANGED[(key, relative)] = this_reading
                # Not before a first reading has ended: siblings that open together read a new workspace at once, and
                # what each finds is of the same first age.
                if key in _CHANGES_SEEN:
                    _CHANGES_SEEN[key] = max(this_reading, _CHANGES_SEEN[key])
            _FILES[(key, relative)] = (stat.st_mtime_ns, stat.st_size, text)
        files[relative] = text
    with _LOCK:
        for gone in [k for k in _FILES if k[0] == key and k[1] not in present]:
            _FILES.pop(gone, None)
            _CHANGED.pop(gone, None)
        _CHANGES_SEEN.setdefault(key, 0)
    return files


def changed_when(repo_root: str | Path, paths: Iterable[str]) -> dict[str, int]:
    """The age of each of `paths`' text, for an order that puts what changed last at the end; {} when one is unknown.

    0 for what stood when this process first read the workspace, then higher for each later reading that found a file
    new or its text changed; files found changed by one reading are of one age. Counted from the text, not taken from
    the file's modification time: a restore or a copy of the workspace writes every file again, in an order that says
    nothing. Measured, the files of a product written in one go and ordered by their times shared 32% of the memory
    between two visits, and 81% as files of one age. A rewrite of the same text is no change. After a restart every
    file is of one age again: the order is the memory's own, and one opening is read again."""
    key = str(Path(repo_root).resolve())
    with _LOCK:
        found = {path: _CHANGED.get((key, path)) for path in paths}
    return {} if None in found.values() else {path: when for path, when in found.items() if when is not None}


#: The section a request names later sprints' criteria under: their tests are not this work's.
_LATER_SPRINTS = "--- What later sprints build"
#: A section of a request naming more product files than this is a listing of the project, not what its work is on.
MOST_FILES_AN_ASK_NAMES = 8
#: A file defining at least this many of the names a request's ask uses is one its work is written against.
LEAST_NAMES_DEFINED = 2
#: The name a definition line defines (`_DEFINES`).
_DEFINED_NAME = re.compile(r"\b(?:class|interface|type|enum|struct|trait|def|func|fn|function\*?|const|let|var)\s+"
                           r"([A-Za-z_][A-Za-z0-9_]*)")


def the_work_s_files(repo_root: str | Path, focus: str, files: dict[str, str]) -> dict[str, int]:
    """The product files a request's own work bears on, each with its place: those its ask names (0), what they
    import by the harness's code graph (1), and the tests of the criteria it names (2). Never raises: {}.

    Measured on one medium run (LF.1468): under `CANONICAL_MEMORY` the request no longer ranked anything, a builder's
    memory was chosen by path, and its work order's `schemas.py` and due acceptance tests were left out while the
    harness's own files were held."""
    try:
        from app.agents import memory_slices
        from app.analysis.file_kinds import classify_file

        from app.agents.request_budget import sections

        ask = memory_slices.the_ask(focus)
        parts = [part for part in sections(ask) if not part.lstrip().startswith(_LATER_SPRINTS)]
        product = [path for path in files if not path.startswith(("docs/", "."))]
        # Named by a section of the ask that names a few files: one that names many is a listing of the project
        # (who owns what, the neighbours, the setup's facts), not what this work is on.
        named: list[str] = []
        for part in parts:
            in_it = [path for path in product if memory_slices.named(part, path, product)]
            if len(in_it) <= MOST_FILES_AN_ASK_NAMES:
                named.extend(path for path in in_it if path not in named)
        found: dict[str, int] = {path: 0 for path in named}
        for path in sorted(memory_slices.imports_of(repo_root, named) & set(product)):
            found.setdefault(path, 1)
        # A file defining the names the ask uses: the shapes and functions its interfaces are written in.
        words = set(re.findall(r"\b[A-Za-z_][A-Za-z0-9_]{4,}\b", "\n".join(parts)))
        for path in product:
            if path not in found and classify_file(path) == "application":
                defined = {m.group(1) for line in _definitions(files[path]) if (m := _DEFINED_NAME.search(line))}
                if len(defined & words) >= LEAST_NAMES_DEFINED:
                    found[path] = 1
        # The tests of the criteria this work is for.
        ids = {i for part in parts for i in _MEASURE.findall(part)}
        if ids:
            for path in product:
                if path not in found and classify_file(path) == "test" and any(
                        re.search(rf"(?<![\w-]){re.escape(i)}(?![\w-])", files[path]) for i in ids):
                    found[path] = 2
        return found
    except Exception:  # noqa: BLE001 - the order by path
        logger.debug("Could not tell which files a request's work bears on", exc_info=True)
        return {}


def _ranked(files: dict[str, str], focus: str, unserved: tuple[str, ...] = (),
            wanted: dict[str, int] | None = None, last: Sequence[str] = ()) -> list[str]:
    """The memory's order: the documents, the files the work bears on (`wanted`, `the_work_s_files`), the product's
    code and configuration, the rest; the harness's own files (`last`) after the product's (LF.1468)."""
    from app.agents.canonical_memory import enabled as canonical_order
    from app.analysis.file_kinds import classify_file

    # The order no request changes, under `CANONICAL_MEMORY` (plan PX.3): the documents first, the same for every
    # stage; the files a visit's request bears on next, fixed for the visit.
    canonical = canonical_order()
    wanted = wanted or {}
    harness_s = set(last)

    def rank(path: str) -> tuple[int, int, str]:
        name = path.rsplit("/", 1)[-1]
        if path in harness_s:
            # The harness writes and keeps these; no work order changes them.
            return (4, 2, path)
        named = not canonical and (path in focus or (len(name) > 4 and name in focus))
        if named and not path.startswith("docs/"):
            return (-1, 0, path)
        if path in wanted and not path.startswith("docs/"):
            return (1, wanted[path], path)
        # A copy nothing serves comes after everything that is the product, so
        # a limited memory holds the served files first (Initiative AQ).
        if any(path.startswith(folder + "/") for folder in unserved):
            return (4, 1, path)
        if path in DOCUMENT_ORDER:
            return (0, DOCUMENT_ORDER.index(path), path)
        if path.startswith("docs/"):
            return (5 if _RECORDS.match(path) else 3, 0, path)
        kind = classify_file(path)
        return (2 if kind in ("application", "config") else 4, 0, path)

    return sorted(files, key=rank)


_HEADING = re.compile(r"^(#{1,4})\s+(.+?)\s*$")
_MEASURE = re.compile(r"\b(?:AC|TC|ADR|DR|SM)-[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*\b")
_WORD = re.compile(r"[a-z][a-z0-9_]{3,}")


def digest_of(text: str, focus: str, budget: int) -> str:
    """`text`'s heading outline with line numbers, then its sections that `focus` points at, within `budget`.

    Measured on one run: a 205 KB specification was over the size a file may
    be held whole, so it was never in memory, and the most-read document of
    the run was read in windows 18 times. A section scores by the criterion
    and record ids (`AC-3`, `TC-AC-3-01`) it shares with the request, then by
    the words of its heading the request uses.
    """
    if budget <= 0:
        return ""
    lines = text.splitlines()
    starts = [(index, match.group(2)) for index, line in enumerate(lines) if (match := _HEADING.match(line))]
    if not starts:
        return ""
    sections = [
        (heading, start, (starts[n + 1][0] if n + 1 < len(starts) else len(lines)))
        for n, (start, heading) in enumerate(starts)
    ]
    outline = "\n".join(f"- lines {start + 1}-{end}: {heading}" for heading, start, end in sections[:300])
    wanted_ids = set(_MEASURE.findall(focus))
    wanted_words = set(_WORD.findall(focus.lower()))

    def score(section: tuple[str, int, int]) -> int:
        heading, start, end = section
        body = "\n".join(lines[start:end])
        return 5 * len(wanted_ids & set(_MEASURE.findall(body))) + len(wanted_words & set(_WORD.findall(heading.lower())))

    room = budget - len(outline) - 200
    chosen: list[tuple[int, int, str]] = []
    for section in sorted(sections, key=score, reverse=True):
        if score(section) <= 0 or room <= 0:
            break
        heading, start, end = section
        body = "\n".join(lines[start:end]).rstrip()
        if len(body) > room:
            body = body[:room].rsplit("\n", 1)[0] + "\n[... the rest of this section: read it by line]"
        chosen.append((start, end, body))
        room -= len(body) + 40
    shown = "\n\n".join(f"[lines {start + 1}-{end}]\n{body}" for start, end, body in sorted(chosen))
    return f"Outline:\n{outline}" + (f"\n\nSections this request points at:\n{shown}" if shown else "")


#: A line that defines something, in the languages the packs cover. With the modifiers C#, Java, PHP and Kotlin write
#: before a class or a function (`public`, `final class`, `public function`): measured, without them no C# or Java
#: product file and 39 of 55 PHP ones were in the map at all.
_DEFINES = re.compile(
    r"^\s*(?:export\s+(?:default\s+)?)?(?:pub(?:\([a-z]+\))?\s+)?"
    r"(?:(?:public|private|protected|internal|static|final|abstract|sealed|partial|readonly|data|open)\s+)*(?:async\s+)?"
    r"(?:function\*?|class|interface|type|enum|struct|trait|record|def|func|fn|module|impl|"
    r"(?:const|let|var)\s+\w+\s*(?::[^=]+)?=\s*(?:async\s*)?(?:\([^)]*\)|\w+)\s*=>)\b.*"
)
#: The most a map of the files left out may take, in characters.
MOST_MAP_CHARACTERS = 20_000
MOST_DEFINITIONS_PER_FILE = 12


#: Files named one by one as left out of the memory, at most; the rest are counted.
MOST_NAMED_LEFT_OUT = 60


def _definitions(text: str) -> list[str]:
    found = []
    for line in text.splitlines():
        if _DEFINES.match(line):
            found.append(" ".join(line.strip().rstrip("{:").split())[:120])
            if len(found) >= MOST_DEFINITIONS_PER_FILE:
                break
    return found


def defines_something(text: str) -> bool:
    """Whether a map of what each file defines (`map_of`) has a line for a file with this text."""
    return bool(_definitions(text))


def _by_relevance(entries: dict[str, list[str]], focus: str, importance: dict[str, int],
                  root: str | Path | None = None) -> list[str]:
    """The files most worth a place first: those `focus` names, their neighbours, those defining its words, the most imported.

    Agentless localises by files, then their definitions; Aider's repository
    map ranks files by how much the rest of the code refers to them. Both
    without a parser per language here: the words and the import counts.
    """
    words = set(_WORD.findall(focus.lower()))
    named = {path for path in entries if path in focus or (len(path.rsplit("/", 1)[-1]) > 4 and path.rsplit("/", 1)[-1] in focus)}
    near: set[str] = set()
    if root is not None and named:
        try:
            from app.analysis.project_graph import build

            graph = build(root)
            near = {other for path in named for other in (*graph.get(path, {}).get("imports", []),
                                                          *graph.get(path, {}).get("imported_by", []))} - named
        except Exception:  # noqa: BLE001 - no graph, no neighbours
            pass

    def score(path: str) -> tuple[int, int, int, str]:
        said = sum(1 for d in entries[path] for w in _WORD.findall(d.lower()) if w in words)
        return (0 if path in named else 1 if path in near else 2, -said, -importance.get(path, 0), path)

    return sorted(entries, key=score)


def map_of(files: dict[str, str], focus: str = "", most_characters: int = MOST_MAP_CHARACTERS,
           importance: dict[str, int] | None = None, root: str | Path | None = None) -> str:
    """For each file, the lines that define something - its functions, classes and types - one file a line.

    A large project's files do not all fit; naming the ones left out told a
    stage nothing about what they hold, so it read them to find out. The
    lines that define something are most of what a reader needs to know
    which one to open (the idea of Aider's repository map, without a parser
    per language).

    While every file fits, the map is in path order, as it always was. Past
    `most_characters` it was cut there too - alphabetically, so on a large
    project the map held `api/` and `app/` and never `src/` - and said
    nothing of the rest. Now the files most worth a place come first
    (`_by_relevance`: by `focus`, else by `importance`, how many files import
    each; with `root`, the code graph's neighbours of the files `focus`
    names next), and a last line counts the files left out.
    """
    entries = {path: found for path in sorted(files) if (found := _definitions(files[path]))}
    lines = [f"- {path}: " + " | ".join(found) for path, found in entries.items()]
    if sum(len(line) for line in lines) <= most_characters:
        return "\n".join(lines)
    chosen: list[str] = []
    used = 0
    for path in _by_relevance(entries, focus, importance or {}, root):
        entry = f"- {path}: " + " | ".join(entries[path])
        if used + len(entry) > most_characters:
            continue
        chosen.append(entry)
        used += len(entry)
    left = len(entries) - len(chosen)
    note = (f"\n({left:,} more files define things not shown here; search for a name or list a folder to find them.)"
            if left else "")
    return "\n".join(chosen) + note


def importance_of(repo_root: str | Path) -> dict[str, int]:
    """How many of the project's files import each one, from the harness's code graph; {} when there is none."""
    try:
        from app.analysis.project_graph import build

        return {path: len(node.get("imported_by") or []) for path, node in build(repo_root).items()}
    except Exception:  # noqa: BLE001
        return {}


def where_things_stand(repo_root: str | Path, files: dict[str, str]) -> str:
    """The workspace's top level, and the project's directory said to be empty when it is.

    Measured on one run: the architect's gathering turns, before any of the
    product existed, listed `.`, `docs`, `notes-api` and `.harness` and
    globbed for `**/package.json` six to eight times a visit - each answer the
    empty project it could have been told about.
    """
    root = Path(repo_root)
    try:
        top = sorted(
            entry.name + ("/" if entry.is_dir() else "") for entry in root.iterdir()
            if not entry.name.startswith(".")
        )
    except OSError:
        return ""
    line = f"Workspace top level: {', '.join(top) or 'nothing'}.\n"
    try:
        from app.tools.repository import pinned_project_directory

        project = pinned_project_directory(root)
    except Exception:  # noqa: BLE001 - the listing alone
        project = None
    if project and not any(path.startswith(f"{project}/") for path in files):
        line += (
            f"The project directory `{project}/` holds no files yet: nothing of the product has been written, "
            "so listing or searching it finds nothing.\n"
        )
    return line + "\n"


#: A fixer's share of the specification: its outline and the sections its defect points at.
FIXER_SPECIFICATION_CHARACTERS = 8_000
#: The documents a fixer is given; the plans that led to the code are named, not held.
FIXER_DOCUMENTS = ("docs/technical_specification.md", "docs/acceptance_criteria.md")
#: The documents a builder on written code is given (`builds_on_code`): a fixer's, and the sprint plan for the part of
#: it the request points at. The other plans - the milestones, the acceptance tests, the stack, the intake, reviews -
#: are records of work done before it, named.
BUILDER_ON_CODE_DOCUMENTS = (*FIXER_DOCUMENTS, "docs/sprint_plan.md")
#: The stages that open on the product's code (`builds_on_code`): a builder, and a review of what the builders wrote.
#: Measured on one run: the sprint's code review, after the testing stage's loop, opened on the plans whole and of the
#: code only an `__init__` and the manifest; it read the four files under review seven times each over four summaries.
_ON_CODE_STAGES = ("specialist_", "code_review_")
#: The stages that build the product from work orders: past their room, their memory outlines what it does not hold
#: (LF.1287) and holds what they wrote and read at each summary (LF.1288). Measured on one medium run: a sprint's
#: backend builder spent 24 minutes reading about six files a call, summarised every two or three calls, one write.
_BUILDER_STAGES = ("specialist_",)
#: The stages that set the project up: what they write is the scaffold, not the product's code.
_SETUP_STAGES = ("stack_setup",)


#: How a request quotes sections of the specification (`technical_lead._the_contracts`), and each quoted section.
_QUOTED_SPECIFICATION = re.compile(r"^--- From the approved technical specification\b[^\n]*---\n(.*?)(?=^--- |\Z)", re.M | re.S)
_QUOTED_HEADING = re.compile(r"^([A-Z][\w ()/-]*):$", re.M)


def _without_the_quoted_sections(document: str, request: str) -> tuple[str, list[str]]:
    """`document` less the `## ` sections `request` quotes under the same heading, and their names.

    Measured on three runs: the technical lead's request quoted the specification's contract sections (~31k
    characters) while its memory held the whole specification again.
    """
    found = _QUOTED_SPECIFICATION.search(request or "")
    if not found:
        return document, []
    quoted = {" ".join(h.lower().split()) for h in _QUOTED_HEADING.findall(found.group(1))}
    kept: list[str] = []
    dropped: list[str] = []
    skipping = False
    for line in document.splitlines(keepends=True):
        if line.startswith("## "):
            name = line[3:].strip()
            skipping = " ".join(name.lower().split()) in quoted
            if skipping:
                dropped.append(name)
        if not skipping:
            kept.append(line)
    return "".join(kept), dropped


#: A request's heading for a workflow document it quotes whole: `--- Approved sprint plan (/docs/sprint_plan.md) ---`.
#: One quoting part of a document says so in the parenthesis (`(/docs/technical_specification.md has the rest)`).
_QUOTED_WHOLE = re.compile(r"^--- [^\n]*\((/?docs/[\w./-]+\.md)\) ---[ \t]*$", re.M)
#: How the memory names a document the request quotes whole, and how a read of one is answered (LF.1469).
QUOTED_WHOLE_SAID = ("Not included because your request quotes it whole, under its heading: use it from there, and to "
                     "cite a line number read just those lines by range (`offset` and `limit`): ")


#: A request's next section heading, which ends the quoted document before it; a cut marker is not one.
_NEXT_SECTION = re.compile(r"^--- (?!TRUNCATED \()[^\n]* ---[ \t]*$", re.M)


def quoted_whole_in(request: str) -> tuple[str, ...]:
    """The workflow documents `request` quotes whole, by workspace path (LF.1469); one quoted cut short - its section
    carries an excerpt's note or a cut marker (`text_budget.EXCERPT_MARK`, `TRUNCATED_MARK`) - is not (LF.1573).

    Measured on one medium run: the architecture review's request held the specification whole while its memory held
    it again as an outline headed "read others by line"; the reviewer read the file 46 times in 51 calls. And on the
    latest: the review's request held 41,388 of the specification's 89,083 characters, said "Use your repository read
    tools to open the full document", and the memory left the specification out and pointed every read of it back
    at the request."""
    from app.agents.text_budget import EXCERPT_MARK, TRUNCATED_MARK

    text = str(request or "")
    found: list[str] = []
    for heading in _QUOTED_WHOLE.finditer(text):
        after = _NEXT_SECTION.search(text, heading.end())
        body = text[heading.end():after.start() if after else len(text)]
        if EXCERPT_MARK in body or TRUNCATED_MARK in body:
            continue
        found.append(heading.group(1).lstrip("/"))
    return tuple(dict.fromkeys(found))


def held_read_refused(path: str, quoted: bool = False) -> str:
    """The refusal of a read of a file the request holds, once reading is decided file by file (TR.2): the file, and
    where its text is. Counted as a pointer by the stall rule, never toward taking the read tool whole (LF.1860)."""
    from app.agents.workspace_backend import READ_REFUSED_FOR_ITS_FILE, READ_REFUSED_MARKER

    where = ("is quoted whole in your request, under the heading that names it" if quoted
             else f"{HELD_POINTER}, whole and as it is now")
    return (f"{READ_REFUSED_MARKER} '{path}' again: it {where}; it has not changed since. Use it, and any lines of it, "
            f"from there. {READ_REFUSED_FOR_ITS_FILE}: a file this conversation does not hold can still be read.")


def held_read_refusal(repo_root: str | Path, path: str, args: dict) -> tuple[str, str] | None:
    """(refusal, how it was decided) for a read of `path` sent with `args` (`offset`, `limit`) while reads are decided
    file by file, when this visit's request quotes the file whole or its memory holds it whole and unchanged; None
    when the read is to be decided against the conversation. For a command that only reads a file (LF.1525), decided
    as `read_file` is here."""
    from app.agents import withheld_records
    from app.agents.stage_memory import store

    visit = store(_VISIT, {})
    if path in (visit.get("quoted_whole") or ()) and not _a_narrow_window(args, current(repo_root).get(path, "")):
        return held_read_refused(path, quoted=True), withheld_records.QUOTED_WHOLE
    held = (visit.get("held") or {}).get(path)
    unchanged = (held is not None and (visit.get("first_held") or {}).get(path, held) == held
                 and current(repo_root).get(path) == held)
    if unchanged and not _a_narrow_window(args, held):
        return held_read_refused(path), withheld_records.HELD_WHOLE
    return None


def held_whole_now(repo_root: str | Path, path: str) -> str:
    """Where this visit's request holds `path` whole, as it is now: "quoted" (a document the request quotes whole),
    "memory" (the project memory, unchanged since), or "" when it does not - for a refusal that must not claim text the
    request does not hold (LF.1861). Never raises."""
    try:
        from app.agents.stage_memory import store

        if not repo_root or not path:
            return ""
        visit = store(_VISIT, {})
        if path in (visit.get("quoted_whole") or ()):
            return "quoted"
        held = (visit.get("held") or {}).get(path)
        if (held is not None and (visit.get("first_held") or {}).get(path, held) == held
                and current(repo_root).get(path) == held):
            return "memory"
    except Exception:  # noqa: BLE001 - then it is not said to be held
        logger.debug("Could not tell whether the memory holds a file", exc_info=True)
    return ""


def quoted_whole_pointer(path: str) -> str:
    """The answer to a read of a document the request quotes whole."""
    return (f"`{path}` is quoted whole in your request, under the heading that names it; it has not changed since. "
            "Use it from there. To cite a line number, read just those lines with `offset` and `limit`, up to "
            f"{MOST_WINDOW_LINES} of them: those are read from the file.")


#: The stages that plan the work and write no file: the harness's kept files are named to them, not held.
_PLANNING_STAGES = ("technical_lead", "scrum_master")


def _kept_out_for(stage: str, repo_root: str | Path) -> tuple[str, ...]:
    """Files a stage's memory leaves out: the harness's own for a planning stage; the specification for a layered setup.

    A setup on a runner layer writes a few framework files; the specification is the product's (HR2.SS.2: its memory
    held the whole document, and one layered stage wrote the product from it).
    """
    if planning_stage(stage):
        return kept_by_the_harness(repo_root)
    if str(stage or "").startswith("stack_setup"):
        from app.tools.repository import SETUP_SCOPE_FILE

        if (Path(repo_root) / SETUP_SCOPE_FILE).is_file():
            return ("docs/technical_specification.md",)
    return ()


def builds_on_code(repo_root: str | Path, stage: str) -> bool:
    """Whether a builder opens on the product's code an earlier stage wrote: not the setup's scaffold, not its own.

    Measured on one run: a later sprint's testing stage, writing unit tests for the code two sprints had written,
    opened on the workflow's documents whole - every sprint's long sections of the sprint plan among them - and of
    the product only an empty `__init__`; the files its tests were for were named as left out. It read them, the
    conversation was summarised, it read them again: eleven summaries in fifty minutes. Never raises.
    """
    if not str(stage or "").startswith(_ON_CODE_STAGES):
        return False
    try:
        from app.analysis.file_kinds import classify_file
        from app.analysis.project_memory import creators

        written = creators(repo_root)
        for path in current(repo_root):
            author = written.get(path, "")
            if (author and author != stage and not author.startswith(_SETUP_STAGES)
                    and not path.startswith(("docs/", ".")) and classify_file(path) == "application"):
                return True
    except Exception:  # noqa: BLE001 - the memory as before
        logger.debug("Could not tell whether the product has code", exc_info=True)
    return False


#: The stage that writes the acceptance suite.
_SUITE_WRITER = "acceptance_author"


def written_from_the_interface(repo_root: str | Path, stage: str) -> tuple[str, ...]:
    """The product's source a later sprint's suite writer's memory leaves out (PA.12, LF.1362); () for every other
    stage and for a suite written whole or a first sprint's part.

    The request hands it the product's routes, the shapes they take and give, and the earlier tests' helpers
    (`app.acceptance.product_interface`). Measured on one medium run: a later sprint's writer read the product's
    schemas 21 times and a service 19 in one visit of 123 calls, 118 of them reads. Never raises: ()."""
    if not str(stage or "").startswith(_SUITE_WRITER):
        return ()
    try:
        from app.acceptance import by_sprint, product_interface

        if not by_sprint.earlier_files(repo_root):
            return ()
        return tuple(product_interface.the_product_s_source(repo_root, current(repo_root)))
    except Exception:  # noqa: BLE001 - the memory as before
        return ()


def planning_stage(stage: str) -> bool:
    return str(stage or "").startswith(_PLANNING_STAGES)


def kept_by_the_harness(repo_root: str | Path) -> tuple[str, ...]:
    """The workspace paths of the files the harness writes and keeps for this run's pack; () when none. Never raises."""
    try:
        from app.stacks import contract

        found = contract.the_pack(repo_root)
        if found is None:
            return ()
        project = str((found[1] or {}).get("project") or "")
        return tuple(f"{project}/{name}" if project else name for name in found[0].kept_files)
    except Exception:  # noqa: BLE001 - held as before
        return ()


def render(repo_root: str | Path, budget_characters: int, focus: str = "",
           for_a_fixer: bool = False, kept_out: tuple[str, ...] = (), sliced: bool = False,
           sprint_files: tuple[str, ...] = (), on_code: bool = False,
           documents_at_most: int = 0, review_files: tuple[str, ...] = (),
           numbered_as: str = "", outlined: bool = False,
           interface_only: tuple[str, ...] = (), localised: tuple[str, ...] = (),
           quoted_whole: tuple[str, ...] = (),
           chosen_ranges: dict[str, str] | None = None,
           review_first: bool = False) -> tuple[str, dict[str, str]]:
    """The memory as text within `budget_characters`, and the files it holds by path.

    `for_a_fixer`: the product's code first, the acceptance criteria, and the specification as its outline and the
    sections the defect points at; the other plans named only. Measured over 64 fix attempts: every fixer opened on
    about 164k characters of plans with its failure about 2k of it, and those left open read twice as many files and
    reasoned nearly three times as long as those that fixed their defect. A fixer's file longer than
    `memory_slices.MOST_CHARACTERS_WHOLE` is held as the lines around those its failure names (deep review C3).

    `sliced`: only the product files the request names, and what they import, held whole (`SLICED_MEMORY`).

    `sprint_files`: a re-plan's sprint's own files (`LEAD_REPLAN_REQUEST_SMALLER`): only the product files among them,
    and what they import, held whole, and every document longer than `memory_slices.MOST_CHARACTERS_WHOLE` held as
    its digest. The whole memory as before when none of them is in the project.

    `on_code`: a builder on code earlier stages wrote (`builds_on_code`) is given what a fixer is, as far as a builder
    needs it: the documents of `BUILDER_ON_CODE_DOCUMENTS`, each longer than `memory_slices.MOST_CHARACTERS_WHOLE` as
    its digest, and the other plans named, so the rest of the budget holds the product's code. A slice orders that
    code, the files the request names and what they import first; it leaves none out, since a file the builder is to
    write does not exist yet to import what it builds on.

    `documents_at_most`: each workflow document longer than this is held as its digest - its outline by line and the
    sections the request points at, within this size (a request past its input budget, `render_for_a_stage`).

    `review_files`: the files a review judges (`review_files.under_review`), held first, numbered, within the budget
    less the room the documents' digests need (`REVIEW_DOCUMENTS_ROOM`); the rest of the memory as before after them.
    Given only when today's request and memory would not show them all (`review_files.fits_as_today`).
    `numbered_as` heads each of them after its path (`review_files.numbered_heading`; a review's by default).
    With them, every code file not held whole is in an outline of its definitions and tests with their lines
    (`app.analysis.outline`, LF.1287) in place of the map of the files left out: its room comes first out of the
    room for the whole files, each file held whole gives its share back, and the memory runs the documents, the
    outline, then the files held whole. Measured on one medium run: 13 of 45 files fit whole and the map of the rest
    had no line numbers, so a stage read whole each file it needed one function of.

    `interface_only`: the product's source a later sprint's suite writer is not given (`written_from_the_interface`):
    neither held, outlined nor mapped, and counted in one line of its own.

    `localised`: where a sliced fixer's failure is handled (`app.graph.localised_fix`, FX.2): those files and what they
    import are held whole first, and the locked suite's files its tests' output alone named are not held.

    `quoted_whole`: the workflow documents the request quotes whole (`quoted_whole_in`): neither held nor digested,
    named as in the request (LF.1469).

    `chosen_ranges`: {file: its block} of the lines chosen for a reading stage before it opened
    (`ranges_chosen_first`, PF.4): those blocks first, and every other code file only in the outline (with `outlined`).

    `review_first`: a review's memory held to its room (`OPENING_ROOM_FOR_REVIEWS`, LF.1567): the code under review
    comes first, the files the request's work bears on (`the_work_s_files`) first among it, its configuration and
    tests after it, and no file outside the review is held whole (each is in the outline). Measured on the code
    review the switch was built on: its cut memory held the migration tool's environment script, the manifest, the
    tool's settings file, the requirements files and a module nobody reviewed, and left out the batch's page, its two
    form components, its hook and its authentication module.
    """
    files = current(repo_root)
    if not files or budget_characters <= 0:
        return "", {}
    from app.agents import memory_slices

    ask = memory_slices.the_ask(focus)
    product = [path for path in files if not path.startswith(("docs/", "."))]
    the_slice = memory_slices.the_slice(repo_root, ask, files) if sliced else None
    if sliced and localised:
        from app.graph import localised_fix

        the_slice = localised_fix.held_whole(repo_root, the_slice, files, localised)
    replan = _the_sprint_s_slice(repo_root, sprint_files, files) if sprint_files else None
    if replan is not None:
        the_slice = replan
    first: set[str] = set()
    if on_code and the_slice is not None:
        first, the_slice = the_slice, None
    # Past the room, the files the request is about held as the definitions it reaches (`DEFINITIONS_BEFORE_FILES`).
    from app.agents import definitions_before_files

    by_definitions = definitions_before_files.for_the_memory(
        repo_root, files, ask, budget_characters, for_a_fixer=for_a_fixer, localised=localised,
        the_slice=first or the_slice) if (for_a_fixer or sliced) and replan is None else {}
    if chosen_ranges:
        by_definitions = {**by_definitions, **chosen_ranges}
    held: dict[str, str] = {}
    #: Each block that is a file held whole, as it is, with its path: what this request chose of a file is not one.
    whole: dict[str, str] = {}
    parts: list[str] = []
    from app.agents.canonical_memory import enabled as canonical_order

    canonical = canonical_order()
    after_the_rest: list[str] = []
    # A fixer's documents ahead of its code, the same blocks in a stable order (`STABLE_MEMORY_ORDER`, off until
    # measured): those held whole first, then the digests its defect chose.
    from app.agents import stable_memory_order

    stable = for_a_fixer and stable_memory_order.enabled()
    placed_by_age = stable if for_a_fixer else canonical
    whole_documents: list[str] = []
    chosen_documents: list[str] = []
    left_out: list[str] = []
    kept_named: list[str] = []
    used = 0
    try:
        from app.stacks.scaffold import folders_nothing_serves

        unserved = tuple(folders_nothing_serves(repo_root))
    except Exception:  # noqa: BLE001 - the order stands as it was
        unserved = ()
    try:
        from app.acceptance.sprint_scope import later_sprints_files

        later = later_sprints_files(repo_root)
    except Exception:  # noqa: BLE001 - every file is due
        later = {}
    held_back: list[str] = []
    from app.agents.stable_prefix import document_limit

    shorter_documents = document_limit(files)
    # The files this request's work bears on first, once the project is past the memory's room (LF.1468): within it
    # every file is held whatever the order, and under `CANONICAL_MEMORY` siblings keep sharing the same bytes.
    past_its_room = sum(map(len, files.values())) > budget_characters
    wanted = the_work_s_files(repo_root, focus, files) if past_its_room or not canonical else {}
    ranked = _ranked(files, focus, unserved, wanted=wanted, last=kept_by_the_harness(repo_root))
    if localised:
        # Where the failure is handled first, before the other files its evidence names (FX.2).
        first_of_all = [path for path in localised if path in files]
        ranked = first_of_all + [path for path in ranked if path not in set(first_of_all)]
    if chosen_ranges:
        # The lines chosen for a reading stage first (PF.4).
        ranked = [path for path in chosen_ranges if path in files] + [path for path in ranked if path not in chosen_ranges]
    not_given = set(interface_only)
    under_review = [path for path in dict.fromkeys(review_files) if path in files and not path.startswith("docs/")
                    and path not in not_given]
    if review_first and under_review:
        under_review = _code_the_work_bears_on_first(repo_root, focus, files, under_review)
    review_room = budget_characters - min(REVIEW_DOCUMENTS_ROOM, budget_characters // 4)
    # Past the size gate (a review or reading stage's files under review), every code file not held whole is in an
    # outline with its line ranges (LF.1287), its room taken before the whole files are chosen: each file held whole
    # gives its outline's room back.
    outline_blocks: dict[str, str] = {}
    if under_review or outlined:
        from app.analysis import outline

        outline_blocks = {path: outline.block(path, files[path]) for path in ranked
                          if not path.startswith("docs/") and path not in kept_out and path not in later
                          and path not in not_given and not _RECORDS.match(path)}
    outline_most = int(review_room * OUTLINE_SHARE)
    outline_left = sum(map(len, outline_blocks.values()))

    def outline_room(holding: str = "") -> int:
        """The outline's room once `holding` is held whole; 0 when there is no outline."""
        return min(outline_most, outline_left - len(outline_blocks.get(holding, "")))

    if under_review:
        ranked = under_review + [p for p in ranked if p not in set(under_review)]
    elif for_a_fixer:
        ranked = [p for p in ranked if not p.startswith("docs/")] + [p for p in ranked if p.startswith("docs/")]
    elif on_code:
        # The documents first, each held to a digest's size, then the code with the rest of the budget.
        ranked = ([p for p in ranked if p.startswith("docs/")] + [p for p in ranked if p in first]
                  + [p for p in ranked if not p.startswith("docs/") and p not in first])
    in_the_request: list[str] = []
    for path in ranked:
        text = files[path]
        if path in quoted_whole:
            in_the_request.append(path)
            continue
        if for_a_fixer and path.startswith("docs/"):
            if path not in FIXER_DOCUMENTS:
                left_out.append(path)
                continue
            if path.endswith("technical_specification.md"):
                digest = digest_of(text, focus, min(FIXER_SPECIFICATION_CHARACTERS, max(0, budget_characters - used)))
                if digest:
                    block = f"=== {path} (outline and the sections this defect points at; read others by line) ===\n{digest}\n"
                    (chosen_documents if stable else parts).append(block)
                    used += len(block)
                continue
        if _RECORDS.match(path) or (on_code and path.startswith("docs/") and path not in BUILDER_ON_CODE_DOCUMENTS):
            left_out.append(path)
            continue
        if path in kept_out:
            # Measured on one run: the technical lead's memory held the harness's 44k `test-setup.mjs`.
            kept_named.append(path)
            continue
        if path in not_given:
            continue
        if path in later:
            # A later sprint's tests, handed over whole, read as this sprint's
            # work (see `app.acceptance.sprint_scope`); the snapshot held them
            # back and the memory now stands in for it.
            held_back.append(f"{path} ({', '.join(later[path])})")
            continue
        # A file chosen to be held first - what the stage wrote and read, after a summary - is held whole where it fits,
        # and as its definitions only where it does not (M2.41: held as definitions, each was read again whole).
        if path in by_definitions and (path not in under_review or chosen_ranges):
            if under_review and not chosen_ranges and used + len(by_definitions[path]) > budget_characters:
                left_out.append(path)
                continue
            parts.append(by_definitions[path])
            used += len(by_definitions[path])
            continue
        if chosen_ranges and path in outline_blocks and _a_code_file(path):
            # A reading stage holds the lines chosen for it; its other code is in the outline, read by range (PF.4).
            left_out.append(path)
            continue
        if path in under_review:
            from app.agents.review_files import NUMBERED_MARK, numbered

            block = f"=== {path} {numbered_as or NUMBERED_MARK}\n{numbered(text)}\n"
            if len(text) > LARGEST_FILE_CHARACTERS or used + len(block) + outline_room(path) > review_room:
                shorter = by_definitions.get(path, "")
                if shorter and used + len(shorter) + outline_room(path) <= review_room:
                    parts.append(shorter)
                    used += len(shorter)
                else:
                    left_out.append(path)
                continue
            parts.append(block)
            held[path] = text
            used += len(block)
            outline_left -= len(outline_blocks.get(path, ""))
            continue
        if the_slice is not None and path in product and path not in the_slice:
            # Not named by this request, nor imported by a file it names (`SLICED_MEMORY`).
            left_out.append(path)
            continue
        if for_a_fixer and path in product and len(text) > memory_slices.MOST_CHARACTERS_WHOLE:
            # Measured: one fixer was handed a 28.7k test file its defect never named. Its failing lines, not the file.
            lines = memory_slices.lines_named(ask, path, product)
            block = memory_slices.windowed_block(path, text, lines) if lines else ""
            if block and used + len(block) <= budget_characters:
                parts.append(block)
                used += len(block)
                continue
            if not memory_slices.named(ask, path, product):
                left_out.append(path)
                continue
        quoted_sections: list[str] = []
        if path.endswith("technical_specification.md"):
            text, quoted_sections = _without_the_quoted_sections(text, focus)
            if quoted_sections:
                text += ("\n(Not repeated here because this request quotes them in full: " + ", ".join(quoted_sections)
                         + ".)\n")
        block = f"=== {path} ===\n{text.rstrip()}\n"
        # A small product's documents are held as a digest sooner (`STABLE_STAGE_PREFIX`, off until measured).
        largest = (shorter_documents or LARGEST_FILE_CHARACTERS) if path.startswith("docs/") else LARGEST_FILE_CHARACTERS
        if (replan is not None or on_code) and path.startswith("docs/"):
            largest = min(largest, memory_slices.MOST_CHARACTERS_WHOLE)
        if documents_at_most and path.startswith("docs/"):
            largest = min(largest, documents_at_most)
        if len(text) > largest and path.endswith(".md"):
            # Too large to hold whole: its outline and the sections this
            # stage's request points at, so it is not read window by window.
            digest = digest_of(text, focus, min(largest, budget_characters - used - outline_room()))
            if digest:
                block = f"=== {path} (outline and the sections this request points at; read others by line) ===\n{digest}\n"
                # Chosen by the request's words, so after what every request shares (plan PX.3).
                (chosen_documents if stable and path.startswith("docs/")
                 else after_the_rest if canonical else parts).append(block)
                used += len(block)
                continue
        if (len(text) > LARGEST_FILE_CHARACTERS or used + len(block) + outline_room(path) > budget_characters
                or (review_first and under_review and not path.startswith("docs/"))):
            left_out.append(path)
            continue
        (whole_documents if stable and path.startswith("docs/") else parts).append(block)
        held[path] = text
        if not quoted_sections:
            whole[block] = path
        used += len(block)
        outline_left -= len(outline_blocks.get(path, ""))
    stable = stable and bool(whole_documents or chosen_documents)
    parts = whole_documents + chosen_documents + parts + after_the_rest
    outlined_text, in_the_outline = _the_outline(repo_root, files, outline_blocks, held, outline_most, focus,
                                                 canonical)
    if under_review or outlined:
        # What changes least first: the documents, the outline, then the files held whole (LF.1288 chooses those
        # again at a summary, so the server's cache holds up to them).
        parts = ([b for b in parts if b.startswith("=== docs/")] + ([outlined_text] if outlined_text else [])
                 + [b for b in parts if not b.startswith("=== docs/")])
        left_out = [path for path in left_out if path not in in_the_outline]
    if placed_by_age:
        # Chosen as above, then placed: the files held whole, the last changed at the end, then what this request
        # chose of the rest (LF.2457, LF.2458). The outline comes after the files held whole: it names the others, so
        # it changes whenever those do, and ahead of them it left only the documents to the server's cache.
        from app.agents.oldest_change_first import placed

        own_order = _ranked(files, "", unserved, last=kept_by_the_harness(repo_root))
        changed = changed_when(repo_root, own_order)
        parts = placed(parts, whole, {path: (changed[path], place) for place, path in enumerate(own_order)}
                       if changed else {}, for_a_fixer=for_a_fixer, sliced=the_slice is not None, outline=outlined_text)
    if not parts:
        return "", {}
    head = (
        "[Project memory: the workflow's documents and the project's files as they are now, kept current "
        "by the harness. Use them as they are here; read a file only if it is named at the end as not "
        "included." + (" " + stable_memory_order.SAID if stable else "")
        + (" " + _replan_said() if replan is not None
           else " " + memory_slices.SAID if the_slice is not None else "") + "]\n\n"
    ) + where_things_stand(repo_root, files)
    # Named one by one only up to `MOST_NAMED_LEFT_OUT`, in the memory's own
    # order: a large project's left-out list was every path it has, larger
    # than the memory itself and outside its budget.
    named = left_out[:MOST_NAMED_LEFT_OUT]
    more = len(left_out) - len(named)
    tail = ("\nNot included here (read when needed): " + ", ".join(named)
            + (f", and {more:,} more (list a folder or search to find them)" if more else "") + "\n") if left_out else ""
    if in_the_request:
        tail += "\n" + QUOTED_WHOLE_SAID + ", ".join(in_the_request) + "\n"
    if kept_named:
        tail += ("\nNot included because the harness writes and keeps them, and no work order changes them: "
                 + ", ".join(kept_named) + "\n")
    if held_back:
        tail += ("\nNot included because every test in them is for a criterion a later sprint builds: "
                 + ", ".join(held_back) + "\n")
    source = [path for path in ranked if path in not_given]
    if source:
        tail += (f"\nNot included: the product's source, {len(source)} files ("
                 + ", ".join(source[:MOST_SOURCE_NAMED]) + (", ..." if len(source) > MOST_SOURCE_NAMED else "")
                 + "). This sprint's tests are written from its interface, which the request gives - its routes, "
                 "the shapes they take and give, and the earlier tests' helpers - not from its source.\n")
    sources = {path: files[path] for path in left_out if not path.startswith("docs/") and not outline_blocks}
    # Ranked by the request only when the memory's order may follow it
    # (`CANONICAL_MEMORY` off); otherwise by what does not change between
    # requests, so the memory stays the same, and cached, from call to call.
    shapes = map_of(sources, focus="" if canonical else focus,
                    importance=importance_of(repo_root) if sum(map(len, sources.values())) > MOST_MAP_CHARACTERS else None)
    if shapes:
        tail += "\nWhat those files define (read one when you need its body):\n" + shapes + "\n"
    return head + "\n".join(parts) + tail, held


def _code_the_work_bears_on_first(repo_root: str | Path, focus: str, files: dict[str, str],
                                  under_review: list[str]) -> list[str]:
    """`under_review` with its code first, then its configuration, then its tests; within each, the files the
    request's work bears on (`the_work_s_files`) first, by their place, the rest in the request's order (LF.1567)."""
    from app.analysis.file_kinds import classify_file

    wanted = the_work_s_files(repo_root, focus, files)
    group = {"config": 1, "document": 1, "test": 2}

    def key(item: tuple[int, str]) -> tuple[int, int, int]:
        order, path = item
        return (group.get(classify_file(path), 0), wanted.get(path, len(wanted) + 9), order)

    return [path for _, path in sorted(enumerate(under_review), key=key)]


#: The product's source files named one by one in the memory of a suite writer not given them, at most.
MOST_SOURCE_NAMED = 12


def _a_code_file(path: str) -> bool:
    """Whether `path` is the product's code or a test, by its name (`file_kinds.classify_file`)."""
    from app.analysis.file_kinds import classify_file

    return classify_file(path) in ("application", "test")


#: The most of a review's room (the budget less the documents' room) its outline of the other files may take.
#: Measured on one medium run: an outline of all 45 files was 18,475 characters in a room of 70,598.
OUTLINE_SHARE = 0.3
#: How the memory heads its outline of the files it does not hold whole (LF.1287).
OUTLINE_HEADING = (
    "=== Outline of the project's other files, not held whole here: each file's definitions and tests, each with "
    "its first and last line. Read only the lines you need, by range (`offset` and `limit`). ==="
)


def _the_outline(repo_root: str | Path, files: dict[str, str], blocks: dict[str, str], held: dict[str, str],
                 most_characters: int, focus: str, canonical: bool) -> tuple[str, set[str]]:
    """The memory's outline of the files in `blocks` it does not hold whole, and the files it names; ("", set())
    for none. Past `most_characters` the files most worth a place first (`_by_relevance`), the rest counted."""
    from app.analysis import outline

    left = {path: text for path, text in blocks.items() if path not in held}
    if not left:
        return "", set()
    order: list[str] = []
    if sum(map(len, left.values())) > most_characters:
        order = _by_relevance(outline.texts_of(left, files), "" if canonical else focus, importance_of(repo_root))
    shown = set(outline.shown_of(left, most_characters, order))
    return OUTLINE_HEADING + "\n" + outline.rendered_blocks(left, most_characters, order), shown


def _the_sprint_s_slice(repo_root: str | Path, sprint_files: tuple[str, ...], files: dict[str, str]) -> set[str] | None:
    """The product files a re-plan's memory holds whole: the sprint's own and what they import; None to hold all."""
    from app.agents import memory_slices

    product = [path for path in files if not path.startswith(("docs/", "."))]
    named = "\n".join(sprint_files)
    chosen = {path for path in product if memory_slices.named(named, path, product)}
    if not chosen:
        return None
    return chosen | (memory_slices.imports_of(repo_root, chosen) & set(product))


def render_for_a_replan(repo_root: str | Path, budget_characters: int, opening: str, sprint_files: tuple[str, ...],
                        kept_out: tuple[str, ...] = (),
                        quoted_whole: tuple[str, ...] = ()) -> tuple[str, dict[str, str], str]:
    """A re-plan's memory, the files it holds and the request it goes with (`LEAD_REPLAN_REQUEST_SMALLER`).

    `quoted_whole`: the documents the request quotes whole (`quoted_whole_in`), held once - in the request - and named
    in the memory as there (LF.1566). Measured on a re-plan: the lead's request quoted the sprint plan under
    `--- Approved sprint plan (/docs/sprint_plan.md) ---` while its memory held `docs/sprint_plan.md` whole again.

    Never longer than the request it replaces: the memory, the request and the line naming the held files together
    are held to the length they have without the switch, the request less its list of the sprint's files. Measured
    on a small window: the budget the sliced files freed filled with the documents the whole memory had to leave out,
    and the request grew. So the smaller memory gets no more budget than the whole one used, and where it is still
    not shorter, the whole memory and the request without the list are sent, as with the switch off.
    """
    from app.agents import prompt_size

    plain = opening.replace(prompt_size.sprint_files_section(list(sprint_files)), "", 1)
    whole, whole_held = render(repo_root, budget_characters, plain, kept_out=kept_out, quoted_whole=quoted_whole)

    def length(memory: str, held: dict[str, str], request: str) -> int:
        return (len(memory) + 2 if memory else 0) + len(request) + len(files_held_line(list(held)))

    smaller, smaller_held = render(repo_root, min(budget_characters, len(whole)), opening, kept_out=kept_out,
                                   sprint_files=sprint_files, quoted_whole=quoted_whole)
    if smaller and length(smaller, smaller_held, opening) < length(whole, whole_held, plain):
        return smaller, smaller_held, opening
    return whole, whole_held, plain


def _without_the_list(messages: list[Any], opening: str, request: str) -> list[Any]:
    """`messages` with the opening request as `request` (the re-plan's list of files taken out), or as they are."""
    if request == opening:
        return messages
    from langchain_core.messages import HumanMessage

    for index, message in enumerate(messages):
        if getattr(message, "type", None) == "human" and getattr(message, "content", None) == opening:
            return [*messages[:index], HumanMessage(content=request, additional_kwargs=dict(
                getattr(message, "additional_kwargs", None) or {})), *messages[index + 1:]]
        if isinstance(message, dict) and message.get("role") == "user" and message.get("content") == opening:
            return [*messages[:index], {**message, "content": request}, *messages[index + 1:]]
    return messages


def _replan_said() -> str:
    from app.agents.prompt_size import REPLAN_SAID

    return REPLAN_SAID


def _the_sprint_s_files(stage: str, opening: str) -> tuple[str, ...]:
    """A lead's re-plan's sprint files, while `LEAD_REPLAN_REQUEST_SMALLER` is on; () otherwise."""
    if not str(stage or "").startswith("technical_lead"):
        return ()
    from app.agents import review_files

    if review_files.held_named_in(opening):
        return ()  # the files it reads are held numbered instead (LF.1286)
    from app.agents import prompt_size

    if not prompt_size.lead_replan_smaller_switch.enabled():
        return ()
    return tuple(prompt_size.sprint_files_in(opening))


def _arguments_for(repo_root: str | Path, stage: str) -> dict[str, Any]:
    """How `render` is called for a stage that is not a fixer cut to its target."""
    from app.agents import memory_slices

    return dict(for_a_fixer=str(stage or "").startswith("defect_fix"), kept_out=_kept_out_for(stage, repo_root),
                sliced=memory_slices.enabled() and str(stage or "").startswith(("defect_fix", "specialist_")),
                on_code=builds_on_code(repo_root, stage),
                interface_only=written_from_the_interface(repo_root, stage))


#: The room a review's memory leaves after the files under review for the documents' digests, at most a quarter.
REVIEW_DOCUMENTS_ROOM = 12_000


def render_for_a_review(repo_root: str | Path, model: Any, opening: str, stage: str,
                        review_files: Sequence[str], budget: int | None = None,
                        quoted_whole: tuple[str, ...] = (), review_first: bool = False) -> tuple[str, dict[str, str]]:
    """A review's memory with `review_files` held first, numbered, and each long document as its digest (LF.1284);
    another reading stage's the same way (`review_files.READING_STAGES`, LF.1286).

    The budget is the model's share whatever the request's size: the files the request names as held are exactly
    those this holds (`review_files.held_for_review` renders it to find them), so it is not cut again to the input
    budget as other requests are (`_within_its_budget`). `budget`: a smaller one, for a memory chosen again after a
    summary whose opening leaves no room (`_room_the_opening_leaves`)."""
    from app.agents.review_files import numbered_heading

    return render(repo_root, budget or budget_for(model), opening, **_arguments_for(repo_root, stage),
                  documents_at_most=DOCUMENTS_PAST_THE_BUDGET, review_files=tuple(review_files),
                  numbered_as=numbered_heading(stage), quoted_whole=tuple(quoted_whole), review_first=review_first)


def render_for_a_stage(repo_root: str | Path, model: Any, opening: str, stage: str,
                       noted: bool = True, framing: int = 0,
                       quoted_whole: tuple[str, ...] = ()) -> tuple[str, dict[str, str]]:
    """The memory a stage's opening request is given, and the files it holds (not a lead's re-plan's).

    A fixer whose request was cut to its size target (`fixer_request_shape.reshaped`) is given the memory cut the same
    way (LF.1270): the files its evidence names and what they import held whole, the rest named, within what the
    target leaves beside the request. The fix request reads this too, to tell whether it is past its target.

    Any other stage whose request and memory together are past its input budget (`request_budget.opening_target`,
    LF.1274) is given the memory within what the budget leaves beside its request (at least
    `request_budget.MEMORY_LEAST_SHARE` of it), each long workflow document as its outline by line and the sections
    the request points at (`documents_at_most`) - with `REQUEST_BUDGET_FOR_EVERY_STAGE` on (off until measured: small
    runs open past the budget too). Measured on a medium run: every builder of the first sprint, the lead, the
    planner, the reviews and the suite's author opened on 157,000-198,000 characters, 53,000-69,000 of them the
    specification's sections beside the parts of it their requests already quoted. Within the budget it is as before.
    One `request_budget` record a visit says which, and with the switch off what would have been cut (none with
    `noted` False: the size gate of a review asking what today's memory holds, `review_files.fits_as_today`).
    Whatever the switch says, the memory is cut the same way when `framing` (the call's system prompt and tool
    descriptions, in characters) with the request and the memory fills `opening_room.OPENING_SHARE` of the stage's
    summary trigger (PA.1): such a stage is summarised from its first calls.

    A review, or another reading stage (`review_files.READING_STAGES`, LF.1286), whose request names the files its
    memory holds (`review_files.held_section`) is given `render_for_a_review` (LF.1284).
    """
    fixer = str(stage or "").startswith("defect_fix")
    if fixer:
        from app.graph import fixer_request_shape

        if fixer_request_shape.reshaped(opening):
            from app.agents.request_budget import fixer_target
            from app.graph import localised_fix

            # Within what the call's system prompt and tool descriptions leave of half its summary trigger (FX.3).
            target = fixer_target(model, framing)
            least = int(target * fixer_request_shape.MEMORY_LEAST_SHARE)
            evidence = fixer_request_shape.the_evidence(opening)
            return render(repo_root, min(budget_for(model), max(least, target - len(opening))), evidence,
                          for_a_fixer=True, sliced=True, localised=localised_fix.files_in(evidence))
    chosen = _ranges_chosen_for(repo_root, model, opening, stage, noted, quoted_whole)
    if chosen is not None:
        return _within_its_budget(repo_root, model, opening, stage, chosen[0], chosen[1], chosen[2], noted=noted,
                                  framing=framing)
    from app.agents import review_files

    named = review_files.held_named_in(opening) if not fixer and review_files.holds_what_it_reads(stage) else ()
    if named:
        memory, held = render_for_a_review(repo_root, model, opening, stage, named, quoted_whole=quoted_whole)
        cut = _a_review_within_its_room(repo_root, model, opening, stage, named, memory, held, framing,
                                        quoted_whole, noted)
        if cut is not None:
            return cut
        if noted:
            _noted_as_built(stage, model, opening, memory)
        return memory, held
    arguments = _arguments_for(repo_root, stage)
    if quoted_whole:
        arguments = {**arguments, "quoted_whole": tuple(quoted_whole)}
    if fixer:
        from app.graph import localised_fix

        # Where its failure is handled first (FX.2); sized with its request (`nodes.fixes._sized_to_its_target`).
        return render(repo_root, budget_for(model), opening, **arguments, localised=localised_fix.files_in(opening))
    memory, held = render(repo_root, budget_for(model), opening, **arguments)
    if str(stage or "").startswith(_BUILDER_STAGES) and memory and not _holds_every_code_file(
            repo_root, stage, held, current(repo_root)):
        # A builder past its room: the code files it does not hold are outlined with their lines (LF.1287).
        arguments = {**arguments, "outlined": True}
        memory, held = render(repo_root, budget_for(model), opening, **arguments)
    return _within_its_budget(repo_root, model, opening, stage, memory, held, arguments, noted=noted,
                              framing=framing)


def _ranges_chosen_for(repo_root: str | Path, model: Any, opening: str, stage: str, ask: bool,
                       quoted_whole: tuple[str, ...]) -> tuple[str, dict[str, str], dict[str, Any]] | None:
    """A reading stage's memory past its room, holding the lines one short call chose for it, its held files and the
    arguments it was rendered with (`RANGES_CHOSEN_BEFORE_A_READING_STAGE`, PF.4); None for the memory as before.
    Asked only when `ask` (not the size gate's look at what a stage is shown). A suite writer given only the product's
    interface is left as it is. Never raises: None."""
    try:
        from app.agents import ranges_chosen_first

        if not ranges_chosen_first.enabled() or not ranges_chosen_first.applies(stage):
            return None
        arguments = _arguments_for(repo_root, stage)
        if arguments.get("interface_only"):
            return None
        files = current(repo_root)
        ranges = ranges_chosen_first.chosen(repo_root, model, opening, stage, files, budget_for(model), ask=ask)
        if not ranges:
            return None
        arguments = {**arguments, "outlined": True, "chosen_ranges": ranges_chosen_first.blocks(files, ranges)}
        if quoted_whole:
            arguments["quoted_whole"] = tuple(quoted_whole)
        memory, held = render(repo_root, budget_for(model), opening, **arguments)
        return (memory, held, arguments) if memory else None
    except Exception:  # noqa: BLE001 - the memory as before
        logger.debug("Could not hold the lines chosen for a reading stage", exc_info=True)
        return None


def _a_review_within_its_room(repo_root: str | Path, model: Any, opening: str, stage: str, named: Sequence[str],
                              memory: str, held: dict[str, str], framing: int, quoted_whole: tuple[str, ...],
                              noted: bool) -> tuple[str, dict[str, str]] | None:
    """A review's memory rendered within the room its opening leaves, under `OPENING_ROOM_FOR_REVIEWS` when its
    framing, request and memory fill `opening_room.OPENING_SHARE` of its summary trigger (LF.1472); None to keep
    `memory`. Never raises: None."""
    try:
        from app.agents import opening_room, request_budget

        if not opening_room.for_reviews_switch.enabled():
            return None
        built = len(opening) + len(memory) + 2
        share = opening_room.leaves_no_room(framing + built, model)
        target = request_budget.opening_target(model)
        if share is None or built <= target:
            return None
        room = min(budget_for(model), max(int(target * request_budget.MEMORY_LEAST_SHARE), target - len(opening) - 2))
        # The code under review first, and nothing outside the review held whole (LF.1567).
        smaller, smaller_held = render_for_a_review(repo_root, model, opening, stage, named, budget=room,
                                                    quoted_whole=quoted_whole, review_first=True)
        if not smaller or len(smaller) >= len(memory):
            return None
        if noted:
            request_budget.noted(stage, built=built, sent=len(opening) + len(smaller) + 2, target=target,
                                 fitted=request_budget.Fitted(
                                     text=smaller, built=len(memory), target=target,
                                     left_out=[p for p in held if p not in smaller_held]),
                                 applied=True, message=opening_room.SAID_FOR_A_REVIEW.format(share=share))
        return smaller, smaller_held
    except Exception:  # noqa: BLE001 - the memory as rendered
        logger.debug("Could not hold a review's memory to its room", exc_info=True)
        return None


def as_the_stage_opens(repo_root: str | Path, model: Any, opening: str, stage: str) -> tuple[str, dict[str, str]]:
    """The memory a stage's first call is given and the files it holds, as the middleware renders it - a lead's
    re-plan's (`render_for_a_replan`) or `render_for_a_stage` - without recording it: what a stage is shown today,
    for the size gate of `review_files.fits_as_today`."""
    sprint_files = _the_sprint_s_files(stage, opening)
    if sprint_files:
        memory, held, _ = render_for_a_replan(repo_root, budget_for(model), opening, sprint_files,
                                              kept_out=_kept_out_for(stage, repo_root),
                                              quoted_whole=quoted_whole_in(opening))
        return memory, held
    return render_for_a_stage(repo_root, model, opening, stage, noted=False)


def _noted_as_built(stage: str, model: Any, opening: str, memory: str) -> None:
    try:
        from app.agents import request_budget

        request_budget.noted(stage, built=len(opening) + (len(memory) + 2 if memory else 0),
                             target=request_budget.opening_target(model))
    except Exception:  # noqa: BLE001 - a record never fails the request
        logger.debug("Could not record a review's request", exc_info=True)


#: The size a long workflow document is held to, as its digest, in the memory of a request past its input budget.
DOCUMENTS_PAST_THE_BUDGET = 12_000


def _within_its_budget(repo_root: str | Path, model: Any, opening: str, stage: str, memory: str,
                       held: dict[str, str], arguments: dict[str, Any], noted: bool = True,
                       framing: int = 0) -> tuple[str, dict[str, str]]:
    """`memory` when it and `opening` are within the stage's input budget; past it, with
    `REQUEST_BUDGET_FOR_EVERY_STAGE` on or an opening that with its `framing` leaves no room before its first summary
    (`opening_room`, PA.1), the memory rendered again within what the budget leaves, long documents as digests -
    otherwise `memory` as it is and the record says what would have been cut. Never raises: `memory` as it is."""
    try:
        from app.agents import request_budget

        def note(*args: Any, **kwargs: Any) -> None:
            if noted:
                request_budget.noted(*args, **kwargs)

        target = request_budget.opening_target(model)
        built = len(opening) + (len(memory) + 2 if memory else 0)
        if built <= target or not memory:
            note(stage, built=built, target=target)
            return memory, held
        room = min(budget_for(model), max(int(target * request_budget.MEMORY_LEAST_SHARE), target - len(opening) - 2))
        smaller, smaller_held = render(repo_root, room, opening, **arguments,
                                       documents_at_most=DOCUMENTS_PAST_THE_BUDGET)
        if not smaller or len(smaller) >= len(memory):
            note(stage, built=built, target=target)
            return memory, held
        documents = [path for path in held if path.startswith("docs/") and path not in smaller_held]
        documents += [path for path in DOCUMENT_ORDER if path not in held and f"=== {path} (outline" in memory
                      and f"=== {path} (outline" in smaller and path not in documents]
        fitted = request_budget.Fitted(
            text=smaller, built=len(memory), target=target,
            cut=[f"{path} as its outline and the sections this request points at (read others by line)"
                 for path in documents],
            left_out=[path for path in held if not path.startswith("docs/") and path not in smaller_held])
        switched = request_budget.for_every_stage_switch.enabled()
        from app.agents import opening_room

        # Past its budget and filling its summary trigger with its framing: cut whatever the switch says (PA.1).
        share = None if switched else opening_room.leaves_no_room(framing + built, model)
        applied = switched or share is not None
        said = (request_budget.SAID_FOR_EVERY_STAGE if switched
                else opening_room.SAID.format(share=share) if share is not None else "")
        note(stage, built=built, sent=len(opening) + len(smaller) + 2, target=target, fitted=fitted,
             applied=applied, message=said)
        if not applied:
            return memory, held  # what would have been cut is in the record (`REQUEST_BUDGET_FOR_EVERY_STAGE` off)
        logger.info("The memory of %s is past its input budget (%d characters with its request, target %d); held "
                    "within %d characters, long documents as digests", stage, built, target, room)
        return smaller, smaller_held
    except Exception:  # noqa: BLE001 - the memory as rendered
        logger.debug("Could not hold a stage's memory to its budget", exc_info=True)
        return memory, held


def budget_for(model: Any) -> int:
    """The memory's share of `model`'s window, in characters."""
    try:
        from app.agents.context_budget import ContextBudget
        from app.models import environment_of

        window = ContextBudget.resolve(environment_of(model)).window_tokens
    except Exception:  # noqa: BLE001 - the deployment's own window
        window = 32_000
    return int(min(MOST_CHARACTERS, window * MEMORY_SHARE * CHARS_PER_TOKEN))


def enabled() -> bool:
    """On in every delivery mode unless `PROJECT_MEMORY` is off: it saves calls and takes nothing out."""
    return str(os.environ.get("PROJECT_MEMORY") or "").strip().lower() not in ("0", "off", "false", "no")


#: Files named in the line that closes the opening request, at most.
MOST_HELD_NAMED = 30


def files_held_line(held: Any) -> str:
    """The line closing the opening request: the files the memory holds whole, or "" for none.

    The memory opens the request and the request can run to 70,000 tokens
    after it; by its end the model read files it held. Measured on one gate
    run: 24 of 142 tool-calling replies did nothing but read files the memory
    held - every review's and the lead's first move - each a model call and
    its reasoning, answered with a pointer. Named again at the end, where the
    model is about to act. Fixed for the visit, so the prompt stays cached.
    """
    names = [str(n) for n in held or () if not str(n).startswith(".")]
    if not names:
        return ""
    shown = ", ".join(f"`{n}`" for n in names[:MOST_HELD_NAMED]) + (
        f" and {len(names) - MOST_HELD_NAMED} more" if len(names) > MOST_HELD_NAMED else "")
    # "As they were when this stage began", not "current": the line is fixed for the visit, and the "[Project memory
    # update]" note at the end of a later request names a file changed since (`changes_since`). Measured: 675 of
    # 1,089 requests called one file both current here and changed there (deep review 2026-11-25, item 8).
    from app.agents import notes_in_place

    # Kept where they were sent, the updates stand through the conversation, not at its end (LF.2460).
    where = ("The notes below that open with \"[Project memory update]\" name every one changed since; reading one none "
             "of them names" if notes_in_place.kept_in_place_switch.enabled()
             else "A note at the end of a request names any changed since; reading one it does not name")
    return (f"\n\n[Already in front of you, whole, in the project memory at the start of this message, as they "
            f"were when this stage began: {shown}. {where} returns nothing new, so work from the memory.]")


def _the_request_first(messages: list[Any]) -> list[int]:
    """The indexes of `messages`, the stage's request first: the first user message before the model's first reply
    that is not one of the harness's notes (`_NOTE_LEADS`); the order as it is when there is none."""
    order = list(range(len(messages)))
    for index, message in enumerate(messages):
        if getattr(message, "type", None) == "ai" or (isinstance(message, dict) and message.get("role") == "assistant"):
            break
        human = getattr(message, "type", None) == "human" or (isinstance(message, dict)
                                                                and message.get("role") in ("user", "human"))
        text = getattr(message, "content", None) if not isinstance(message, dict) else message.get("content")
        if human and isinstance(text, str) and not text.lstrip().startswith(_NOTE_LEADS):
            return [index, *(i for i in order if i != index)]
    return order


def _with_memory(messages: list[Any], memory: str, held: Any = ()) -> list[Any] | None:
    """`messages` with `memory` at the start of the opening request and the files it holds named at its end, or None
    if there is none to put it in.

    The request, not a note the harness put before it (LF.1574): measured on a restarted code review, the memory and
    its line of held files were put on the carry-over note, and the line meant to sit where the model is about to act
    came between the note and the request."""
    from langchain_core.messages import HumanMessage

    from app.observability.transcript import MEMORY_CHARS

    closing = files_held_line(held)
    for index in _the_request_first(messages):
        message = messages[index]
        if getattr(message, "type", None) == "human" and isinstance(getattr(message, "content", None), str):
            # How much of the message is memory, for the transcript's record of
            # what a request carried; the provider never sends it.
            marked = {**(getattr(message, "additional_kwargs", None) or {}), MEMORY_CHARS: len(memory) + 2}
            return [
                *messages[:index],
                HumanMessage(content=memory + "\n\n" + message.content + closing, additional_kwargs=marked),
                *messages[index + 1:],
            ]
        if isinstance(message, dict) and message.get("role") == "user" and isinstance(message.get("content"), str):
            return [*messages[:index], {**message, "content": memory + "\n\n" + message["content"] + closing}, *messages[index + 1:]]
    return None


#: Files whose changes are shown in full when reading is withheld, and the lines of each.
MOST_CHANGED_FILES_SHOWN = 3
MOST_DIFF_LINES_PER_FILE = 24


def _the_read_tool_is_withheld() -> bool:
    try:
        from app.agents.settled_answer import the_read_tool_is_withheld

        return the_read_tool_is_withheld()
    except Exception:  # noqa: BLE001 - then the note names the files, as before
        return False


#: A unified diff's hunk header: `@@ -57,2 +57,4 @@`.
_A_HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
#: The hunks past the cut named by where they are, and the longest first line quoted for each.
MOST_HIDDEN_HUNKS_NAMED = 8
HIDDEN_LINE_CHARS = 90


def _where_the_rest_changed(rest: list[str]) -> str:
    """`: at lines ...` for the hunks of a diff past its cut, each with its first changed line; the rest are in the file.

    Measured on one run: a repair made three edits, and the note showed only the first two before "... 33 more changed
    lines". The model read that as the whole of what it had done ("the update confirms only AC-8 and AC-9 were
    applied"), disbelieved the edit tool's "already applied" and sent the third edit five times more until its tools
    were withheld. A cut note names where the rest is and says those changes are in the file.
    """
    hunks: list[tuple[int, int, str]] = []
    for line in rest:
        header = _A_HUNK.match(line)
        if header:
            start = int(header.group(1))
            hunks.append((start, start + max(int(header.group(2) or 1), 1) - 1, ""))
        elif hunks and not hunks[-1][2] and line[:1] in "+-" and line[1:].strip():
            hunks[-1] = (*hunks[-1][:2], line[:1] + " " + line[1:].strip()[:HIDDEN_LINE_CHARS])
    if not hunks:
        return "; they are in the file now, and `grep` finds any text in it"
    named = [
        (f"line {a}" if a == b else f"lines {a}-{b}") + (f" ({first})" if first else "")
        for a, b, first in hunks[:MOST_HIDDEN_HUNKS_NAMED]
    ]
    if len(hunks) > MOST_HIDDEN_HUNKS_NAMED:
        named.append(f"{len(hunks) - MOST_HIDDEN_HUNKS_NAMED} more place(s)")
    return (
        ", at " + "; ".join(named) + " of the file now. Those changes are in the file too: this shows only the "
        "first of them, not all that was done. `grep` finds any text in it"
    )


def changes_since(snapshot: dict[str, str], now: dict[str, str]) -> str:
    """A note naming what changed since the memory was taken, for the end of a call; "" if nothing did.

    The memory is taken once per stage visit and kept byte for byte (see the
    middleware), so a server's prefix cache holds across the visit; what a
    write changed after that is named here, at the end, where it changes
    nothing before it. A read of a changed file returns the file.
    """
    changed = sorted(path for path, text in snapshot.items() if path in now and now[path] != text)
    gone = sorted(path for path in snapshot if path not in now)
    added = sorted(path for path in now if path not in snapshot and not _RECORDS.match(path))
    lines = []
    if changed and _the_read_tool_is_withheld():
        # The note used to say "read for the current text" to a stage whose
        # read tool had been taken away. What changed is shown instead
        # (Initiative AM).
        lines.append("Changed since the project memory was taken (reading is withheld; this is what changed):")
        for path in changed[:MOST_CHANGED_FILES_SHOWN]:
            shown = list(difflib.unified_diff(
                snapshot[path].splitlines(), now[path].splitlines(), "before", "now", n=1, lineterm="",
            ))
            body = shown[:MOST_DIFF_LINES_PER_FILE]
            more = len(shown) - len(body)
            lines.append(f"{path} ({len(now[path].splitlines())} lines now):")
            lines.extend(f"  {line}" for line in body)
            if more > 0:
                lines.append(f"  ... {more} more changed lines, not shown" + _where_the_rest_changed(shown[len(body):]))
        if len(changed) > MOST_CHANGED_FILES_SHOWN:
            lines.append("Also changed: " + ", ".join(changed[MOST_CHANGED_FILES_SHOWN:40]))
    elif changed:
        lines.append("Changed since the project memory was taken (read for the current text): "
                     + ", ".join(f"{p} ({len(now[p].splitlines())} lines now)" for p in changed[:40]))
    if added:
        lines.append("New since then: " + ", ".join(added[:40]))
    if gone:
        lines.append("Deleted since then: " + ", ".join(gone[:40]))
    return ("[Project memory update]\n" + "\n".join(lines)) if lines else ""


def _a_narrow_window(args: dict, text: str) -> bool:
    """Whether a read asks for a few lines of a file by position (see `MOST_WINDOW_LINES`)."""
    offset, limit = args.get("offset"), args.get("limit")
    if offset in (None, "", 0) and limit in (None, ""):
        return False
    try:
        start = max(int(offset or 1), 1)
        wanted = int(limit) if limit not in (None, "") else text.count("\n") + 1 - start + 1
    except (TypeError, ValueError):
        return False
    return 0 < wanted <= MOST_WINDOW_LINES


#: The longest file a first re-read is answered with whole; a longer one gets the pointer at once.
MOST_LINES_A_FIRST_REREAD_GETS = 400


class _FirstRereadAnswered:
    """`FIRST_REREAD_ANSWERED` as the switch registry reads one: off in code, the compose file turns it on."""

    ON_BY_DEFAULT = False
    #: What the admin page says this switch does.
    explanation = ("A stage's first read of a file it already holds in its opening project memory gets the file's "
                   "numbered lines back; only a second read gets the pointer to the memory. Measured on one run, 28 "
                   "of 197 model calls were such reads answered with a pointer that brought nothing back.")

    @staticmethod
    def enabled() -> bool:
        from app.switches import is_on

        return is_on("FIRST_REREAD_ANSWERED", _FirstRereadAnswered.ON_BY_DEFAULT)


first_reread_switch = _FirstRereadAnswered()


def _numbered(content: str) -> str:
    """`content` with each line's number, as a read of the file shows it."""
    return "\n".join(f"{number:>6}\t{line}" for number, line in enumerate(content.splitlines(), start=1))


#: What the running stage's memory keeps across calls, in `stage_memory`.
_VISIT = "project_memory"
#: The mark a summary leaves in the visit: the files written and the reads it replaced (LF.1288).
_SUMMARISED = "summarised"


def a_summary_was_made(written: Sequence[str], reads: Sequence[Sequence[Any]]) -> None:
    """Mark the running stage's memory to choose again, at its next call, the files it holds whole (LF.1288).

    `written`: the files the stage wrote, oldest first; `reads`: [path, reads] for each file it read, the latest read
    last (`compaction.READS`). Nothing outside a graph run: no stage, no visit to mark."""
    from app.agents.stage_memory import current_stage_key, store

    if current_stage_key() is None:
        return
    store(_VISIT, {})[_SUMMARISED] = {"written": list(written or ()), "reads": [list(r) for r in reads or ()]}


def _chosen_again_at_a_summary(repo_root: str | Path, visit: dict[str, Any], mark: dict[str, Any], model: Any) -> None:
    """After a summary, the visit's memory holds whole the files the stage was reading and writing (LF.1288).

    A summary is the moment a stage loses what it read, and the moment the server's cache after the memory is lost
    anyway. When some code file the stage read or wrote is not held as it is now, the memory is rendered again on
    the files `review_files.chosen_again` puts first (`render_for_a_review`), and the visit's snapshot, held files
    and files as they are now are replaced. Between summaries nothing changes: the memory stays byte for byte.

    Size gate: a visit whose request named no held files (it fit as today at its start) is changed only when today's
    memory, rendered now, would not hold every code file of the product (`_every_code_file_fits`): a product whose
    files fit is as today, whatever the stage wrote. Never raises: the memory as it was."""
    try:
        from app.agents import review_files

        stage = str(visit.get("stage") or "")
        if not review_files.holds_what_it_reads(stage) or not visit.get("snapshot"):
            return
        written = [str(p) for p in mark.get("written") or ()]
        reads = [r for r in mark.get("reads") or () if isinstance(r, (list, tuple)) and len(r) >= 2]
        touched = review_files.chosen_again((), written, reads, repo_root)
        held = visit.get("held") or {}
        now = current(repo_root)
        stale = [path for path in touched if path in now and held.get(path) != now[path]]
        if not stale:
            return
        opening = str(visit.get("opened_on") or "")
        named = review_files.held_named_in(opening)
        if not named and _every_code_file_fits(repo_root, model, opening, stage, now):
            return
        chosen = review_files.chosen_again(named, written, reads, repo_root)
        quoted = tuple(visit.get("quoted_whole") or ())
        memory, now_held = render_for_a_review(repo_root, model, opening, stage, chosen, quoted_whole=quoted)
        room = _room_the_opening_leaves(model, opening, memory, int(visit.get("framing") or 0))
        if room is not None and memory and len(memory) > room:
            # Held to the room its opening was given: rendered whole, the stage opened past its trigger again (PA.1).
            memory, now_held = render_for_a_review(repo_root, model, opening, stage, chosen, budget=room,
                                                   quoted_whole=quoted)
        if not memory or not now_held:
            return
        visit["snapshot"], visit["held"] = memory, now_held
        visit["files"] = dict(current(repo_root))
        visit["first_held"] = dict(now_held)
        visit["held_line"] = [path for path in chosen if path in now_held]
        logger.info("%s: after a summary its memory holds %d files whole, numbered: %s", stage,
                    len(visit["held_line"]), ", ".join(visit["held_line"][:10]))
        from app.agents import fixers_hold_what_they_read

        if fixers_hold_what_they_read.is_a_fixer(stage):
            fixers_hold_what_they_read.note(stage, visit["held_line"])
    except Exception:  # noqa: BLE001 - the memory as it was
        logger.debug("Could not choose a stage's held files again", exc_info=True)


def _room_the_opening_leaves(model: Any, opening: str, memory: str, framing: int) -> int | None:
    """The memory's room beside `opening` when the two are past the input budget and the memory is held to it -
    `REQUEST_BUDGET_FOR_EVERY_STAGE` on, or with `framing` they fill the summary trigger (`opening_room`, PA.1); None
    otherwise. Never raises."""
    try:
        from app.agents import opening_room, request_budget

        target = request_budget.opening_target(model)
        built = len(opening) + len(memory) + 2
        if built <= target:
            return None
        if not (request_budget.for_every_stage_switch.enabled()
                or opening_room.leaves_no_room(framing + built, model) is not None):
            return None
        return min(budget_for(model), max(int(target * request_budget.MEMORY_LEAST_SHARE), target - len(opening) - 2))
    except Exception:  # noqa: BLE001 - the memory as rendered
        return None


def _every_code_file_fits(repo_root: str | Path, model: Any, opening: str, stage: str, now: dict[str, str]) -> bool:
    """Whether the memory a stage would open on now holds every code file of the product (`review_files.under_review`
    of every file): the size gate of a visit that opened as today. The files kept out of its memory on purpose - the
    harness's own, a later sprint's tests - do not count."""
    _, today = as_the_stage_opens(repo_root, model, opening, stage)
    return _holds_every_code_file(repo_root, stage, today, now)


def _holds_every_code_file(repo_root: str | Path, stage: str, held: dict[str, str], now: dict[str, str]) -> bool:
    """Whether `held` holds every code file of the product but those kept out of `stage`'s memory on purpose."""
    from app.agents.review_files import under_review

    try:
        from app.acceptance.sprint_scope import later_sprints_files

        later = set(later_sprints_files(repo_root))
    except Exception:  # noqa: BLE001 - every file is due
        later = set()
    kept = set(_kept_out_for(stage, repo_root)) | later | set(written_from_the_interface(repo_root, stage))
    code = [path for path, _ in under_review(repo_root, [p for p in now
                                                       if not p.startswith("docs/") and p not in kept])]
    return all(path in held for path in code)


def _naming_the_held(messages: list[Any], held: Sequence[str]) -> list[Any]:
    """`messages` with each request's line naming the files held (`review_files.held_section`) naming `held`."""
    from langchain_core.messages import HumanMessage

    from app.agents.review_files import with_the_held_line

    changed: list[Any] = []
    for message in messages:
        if getattr(message, "type", None) == "human" and isinstance(getattr(message, "content", None), str):
            text = with_the_held_line(message.content, held)
            if text != message.content:
                message = HumanMessage(content=text, additional_kwargs=dict(
                    getattr(message, "additional_kwargs", None) or {}), id=getattr(message, "id", None))
        elif isinstance(message, dict) and message.get("role") == "user" and isinstance(message.get("content"), str):
            text = with_the_held_line(message["content"], held)
            if text != message["content"]:
                message = {**message, "content": text}
        changed.append(message)
    return changed


def _the_opening_turn(messages: list[Any]) -> str:
    """The text of every message before the model's first reply: a stage's request may follow a note of its own."""
    texts: list[str] = []
    for message in messages:
        if getattr(message, "type", None) == "ai" or (isinstance(message, dict) and message.get("role") == "assistant"):
            break
        content = getattr(message, "content", None) if not isinstance(message, dict) else message.get("content")
        if isinstance(content, str):
            texts.append(content)
    return "\n".join(texts)


def _text_of(content: Any) -> str | None:
    """A message's text: the string, or the text parts of a list (a request sent with pictures); None for neither."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [str(part.get("text") or "") for part in content if isinstance(part, dict) and part.get("type") == "text"]
        return "\n".join(parts) if parts else None
    return None


#: How the harness's own notes in a stage's opening turn begin - a restarted stage's carry-over (`carry_over`), the
#: empty-project notice (`project_snapshot`), the workspace listing each call is given (`workspace_digest`) and the
#: memory's own notes. None of them is what the stage is asked.
_NOTE_LEADS = ("[Carrying over from your previous attempt", "The project directory `", "The workspace as it stands",
               "[Project memory")


def the_stage_s_ask(messages: list[Any]) -> str:
    """The stage's own request: the user messages before the model's first reply that are not the harness's notes
    (`_NOTE_LEADS`), joined when a request comes as several; else the first message's text.

    The harness puts its notes before the request - a restarted stage's carry-over note, the empty-project notice -
    and the workspace listing after it (`graph.workflow`, `workspace_digest`). Measured: the memory was chosen by the first
    message, so a restarted code review was ranked by its carry-over note and held none of the three files its request
    said were held with their line numbers (one not at all), and every stage that opens on the empty-project notice
    was sized as if its request were that notice's 300 characters."""
    asked: list[str] = []
    for message in messages:
        if getattr(message, "type", None) == "ai" or (isinstance(message, dict) and message.get("role") == "assistant"):
            break
        human = getattr(message, "type", None) == "human" or (isinstance(message, dict)
                                                                and message.get("role") in ("user", "human"))
        text = _text_of(getattr(message, "content", None) if not isinstance(message, dict) else message.get("content"))
        if human and text is not None and not text.lstrip().startswith(_NOTE_LEADS):
            asked.append(text)
    if asked:
        return "\n\n".join(asked)
    first = next(iter(messages), None)
    text = _text_of(getattr(first, "content", None) if not isinstance(first, dict) else (first or {}).get("content"))
    return text or ""


def build_project_memory_middleware(repo_root: str) -> Any:
    """Middleware that hands each call the project memory, and answers a read of what it already holds."""
    from langchain.agents.middleware import AgentMiddleware

    class ProjectMemoryMiddleware(AgentMiddleware):
        name = "ProjectMemoryMiddleware"

        def __init__(self) -> None:
            super().__init__()
            # This instance's own visit, used outside a graph run.
            self._own: dict[str, Any] = {}
            # Behind `NOTES_KEPT_IN_PLACE`: the updates sent, for a conversation outside a graph run.
            self._own_notes: dict[str, Any] = {}

        def _visit(self) -> dict[str, Any]:
            """The visit's memory: the snapshot, the files it holds, the files as the visit began.

            The memory as this visit's first call rendered it, kept byte for
            byte: rendered again on every call it changed with every write, at
            the very start of the conversation, and the server's prefix cache
            missed for everything after it on the next call. Kept in the stage's
            memory, not on this instance: every gated tool call interrupts the
            graph and the node builds the agent afresh on resume (see
            `app.agents.stage_memory`), so on the instance it lasted one write.
            Measured on one gate run, 48 calls re-read 2.4M tokens of prompt the
            server had cached, about 18 minutes, behind a memory rendered again
            with the stage's new file in the middle of it.
            """
            from app.agents.stage_memory import store

            return store(_VISIT, self._own)

        def _with_the_update(self, messages: list[Any], taken: dict[str, str]) -> list[Any]:
            """`messages` ending with what changed since the memory was `taken`, when something did.

            Behind `NOTES_KEPT_IN_PLACE` each update stays where it was sent and the next names only what changed
            after it."""
            from app.agents import notes_in_place

            now = current(repo_root)
            if not notes_in_place.kept_in_place_switch.enabled():
                note = changes_since(taken, now)
                return [*messages, {"role": "user", "content": note}] if note else messages
            withheld = _the_read_tool_is_withheld()
            # A record the workflow writes is never named as new, so never as changed after that either.
            now = {path: text for path, text in now.items() if path in taken or not _RECORDS.match(path)}

            def new(told: dict[bool, dict[str, str]] | None) -> tuple[str, Any] | None:
                # While reading is withheld the changes are shown, not named: each way tells its own, from the memory on.
                note = changes_since((told or {}).get(withheld, taken), now)
                return (note, {**(told or {}), withheld: now}) if note else None

            return notes_in_place.with_notes(messages, "memory update", self._own_notes, new)

        def wrap_model_call(self, request: Any, handler: Callable[[Any], Any]) -> Any:
            messages = getattr(request, "messages", None)
            if not isinstance(messages, list) or not messages or not enabled():
                return handler(request)
            try:
                # The stage's own request, not the note before it (a carry-over, the empty-project notice).
                opening = the_stage_s_ask(messages)
                visit = self._visit()
                if visit.get("snapshot") is None:
                    from app.observability.log_context import _from_the_graph

                    stage = str(_from_the_graph()[1] or "")
                    sprint_files = _the_sprint_s_files(stage, opening)
                    # The documents the opening turn quotes whole: not held again, a read pointed there (LF.1469); a
                    # re-plan's too (LF.1566).
                    visit["quoted_whole"] = list(quoted_whole_in(_the_opening_turn(messages)))
                    if sprint_files:
                        visit["snapshot"], visit["held"], visit["request"] = render_for_a_replan(
                            repo_root, budget_for(getattr(request, "model", None)), opening, sprint_files,
                            kept_out=_kept_out_for(stage, repo_root), quoted_whole=tuple(visit["quoted_whole"]))
                        visit["opening"] = opening
                    else:
                        from app.agents.opening_room import framing_of

                        # The call's system prompt and tool descriptions, for the room its opening leaves (PA.1).
                        visit["framing"] = framing_of(request)
                        visit["snapshot"], visit["held"] = render_for_a_stage(
                            repo_root, getattr(request, "model", None), opening, stage, framing=visit["framing"],
                            quoted_whole=tuple(visit["quoted_whole"]))
                    visit["files"] = dict(current(repo_root))
                    visit["stage"], visit["opened_on"] = stage, opening
                    from app.agents import review_files as _review_files

                    said_held = _review_files.held_named_in(opening)
                    if said_held and any(path not in (visit.get("held") or {}) for path in said_held):
                        # The request's line of held files names what the memory holds (LF.1472).
                        visit["held_line"] = [path for path in said_held if path in (visit.get("held") or {})]
                mark = visit.pop(_SUMMARISED, None)
                if mark is not None:
                    _chosen_again_at_a_summary(repo_root, visit, mark, getattr(request, "model", None))
                if visit.get("held_line") is not None:
                    messages = _naming_the_held(messages, visit["held_line"])
                if visit.get("request") is not None:
                    messages = _without_the_list(messages, visit["opening"], visit["request"])
                memory = visit["snapshot"]
                held = visit.get("held") or {}
                if held:
                    # A summary's line of what the stage read names the files held here as held (LF.1424).
                    from app.agents.compaction import with_held_reads_named

                    messages = with_held_reads_named(messages, list(held))
                # Each file as this visit first held it, so a read of one that
                # changed since - by this stage's own edit - is answered with
                # the file, not "it has not changed since the start".
                first_held = visit.setdefault("first_held", {})
                for held_path, held_content in held.items():
                    first_held.setdefault(held_path, held_content)
                if held:
                    from app.tools.seen_content import remember_if_unseen

                    for held_path, held_content in held.items():
                        remember_if_unseen(held_path, held_content)
                changed = _with_memory(messages, memory, list(held)) if memory else None
                if changed is None and messages is not getattr(request, "messages", None):
                    changed = messages  # a request rewritten here, and no memory to put before it
                if changed is not None:
                    changed = self._with_the_update(changed, visit.get("files") or {})
                    request = request.override(messages=changed)
            except Exception:  # noqa: BLE001 - the stage reads for itself
                logger.debug("Could not hand the project memory to a call", exc_info=True)
            return handler(request)

        def wrap_tool_call(self, request: Any, handler: Callable[[Any], Any]) -> Any:
            call = getattr(request, "tool_call", None) or {}
            args = call.get("args") or {}
            # Any read of a file the memory holds, a window of it included: a
            # third of all reads were windows (`offset`), and every one went
            # to disk for lines already in the conversation.
            visit = self._visit()
            if call.get("name") == "read_file" and visit.get("quoted_whole"):
                from app.agents.settled_answer import reads_decided_per_file, withheld_now

                path = str(args.get("file_path") or args.get("path") or "").strip().lstrip("/")
                if path in visit["quoted_whole"] and not _a_narrow_window(args, current(repo_root).get(path, "")):
                    from langchain_core.messages import ToolMessage

                    if "read_file" not in withheld_now():
                        return ToolMessage(content=quoted_whole_pointer(path), tool_call_id=call.get("id") or "",
                                           name="read_file")
                    if reads_decided_per_file():
                        from app.agents import withheld_records

                        withheld_records.noted_read(withheld_records.QUOTED_WHOLE, path)
                        return ToolMessage(content=held_read_refused(path, quoted=True),
                                           tool_call_id=call.get("id") or "", name="read_file", status="error")
            if call.get("name") == "read_file" and visit.get("held"):
                from app.agents.settled_answer import reads_decided_per_file, withheld_now

                path = str(args.get("file_path") or args.get("path") or "").strip().lstrip("/")
                held = visit["held"].get(path)
                if "read_file" in withheld_now():
                    # The call withheld reading and said a read is refused: the refusal answers it, not a pointer.
                    # Measured on one medium run: a fixer told reading was withheld read one held file six times
                    # more, each answered with this pointer, so the guards that count refusals never saw one
                    # (LF.1405).
                    unchanged = (held is not None and (visit.get("first_held") or {}).get(path, held) == held
                                 and current(repo_root).get(path) == held)
                    if reads_decided_per_file() and unchanged and not _a_narrow_window(args, held):
                        # Reading decided file by file (TR.2): this file is here, so its read is refused as one, by
                        # name; a file the memory does not hold goes on to be decided against the conversation.
                        from langchain_core.messages import ToolMessage

                        from app.agents import withheld_records

                        withheld_records.noted_read(withheld_records.HELD_WHOLE, path)
                        return ToolMessage(content=held_read_refused(path), tool_call_id=call.get("id") or "",
                                           name="read_file", status="error")
                    return handler(request)
                if held is not None and _a_narrow_window(args, held):
                    return handler(request)
                # A file changed since this visit began is read for real once:
                # measured on one run, a fix stage edited a file, read it to see
                # its change, was told six times "it has not changed since",
                # and fell back to `cat`.
                changed_this_visit = (visit.get("first_held") or {}).get(path, held) != held
                if held is not None and not changed_this_visit and current(repo_root).get(path) == held:
                    from app.tools.seen_content import remember

                    remember(path, held)
                    from langchain_core.messages import ToolMessage

                    answered = visit.setdefault("first_rereads_answered", [])
                    # A file the memory holds numbered (a review's, LF.1284) has its lines there already: its
                    # numbered copy in the conversation is the copy a summary deletes and the review reads again.
                    from app.agents.review_files import NUMBERED_START

                    numbered_there = f"=== {path} {NUMBERED_START}" in str(visit.get("snapshot") or "")
                    if (first_reread_switch.enabled() and path not in answered and not numbered_there
                            and held.count("\n") + 1 <= MOST_LINES_A_FIRST_REREAD_GETS):
                        # The first time, the lines themselves: a pointer is a turn that brings nothing back.
                        answered.append(path)
                        return ToolMessage(
                            content=f"{_numbered(held)}\n\n[`{path}` is also held in the project memory at the "
                                    "start of this conversation; a second read of it is answered from there.]",
                            tool_call_id=call.get("id") or "",
                            name="read_file",
                        )
                    return ToolMessage(
                        content=f"`{path}` {HELD_POINTER}, whole and as "
                                "it is now; it has not changed since. Use it, and any lines of it, from there. "
                                + NUMBERED_LINES + POINTER_ENDS_READING,
                        tool_call_id=call.get("id") or "",
                        name="read_file",
                    )
            return handler(request)

    return ProjectMemoryMiddleware()


declare_switch("FIRST_REREAD_ANSWERED", BUILT, reader="first_reread_switch")
