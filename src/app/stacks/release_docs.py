"""A README with run instructions, and for a service an API summary, required at release (plan PN.2, behind `RELEASE_DOCS_REQUIRED`).

A product was released with every criterion passing and nothing a person who
did not write it could start it from: the release packs CI and container
files, and no check asked whether the handoff says how to run the product or
what it serves. With the switch on, the release is held back - like a failing
criterion, at most until its attempts run out, then recorded as a gap - when:

- the project has no README;
- the README names no way to run it: none of the pack's own commands or, with
  no pack, of the commands the project and its suite declare, no `start.sh`, no
  entrypoint, and when no pack covers it no block with a command of its own (one
  showing only a request or an answer says nothing of how to run the product);
- for a product whose locked interface contract has HTTP routes, a route that
  no README or document of the project names, method and path on one line.

Every check reads files; none asks a model.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import shlex
from pathlib import Path
from typing import Any, Callable

from app.stacks.languages import BUILT_BY_NAME, NOT_THE_PRODUCT
from app.switches import declare_switch, is_on

logger = logging.getLogger(__name__)

#: `RELEASE_DOCS_REQUIRED` set to on or off overrides this.
ON_BY_DEFAULT = False
#: README names looked for, project directory first, then the workspace root.
README_NAMES = ("README.md", "README.rst", "README.txt", "README")
#: Documents the harness writes about the run, never the product's own.
_THE_HARNESS_S_DOCS = ("decision_log", "product_intake", "reviews", "sprint", "release-evidence")
_A_PARAMETER = re.compile(r"\{[^}/]*\}|:[A-Za-z_]\w*|<[^>/]*>")
_A_TRAILING_SLASH = re.compile(r"(?<=[\w}])/(?=[\s`|),.;:]|$)")
_A_FENCED_BLOCK = re.compile(r"^```[^\n]*\n(.*?)^```", re.M | re.S)
_AN_INDENTED_LINE = re.compile(r"^(?: {4}|\t|\$ )(\S.*)$", re.M)
#: A line of a block that shows a request or its answer, or says nothing: it runs no product.
_NOT_A_WAY_TO_RUN = re.compile(r"(?:\$\s+)?(?:(?:curl|wget|https?|HTTP/)\b|(?:GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS)\s|[#{}\[\]\"'<]|//)")


def enabled() -> bool:
    return is_on("RELEASE_DOCS_REQUIRED", ON_BY_DEFAULT)


def _the_readme(root: Path, project: str) -> Path | None:
    for base in ([root / project] if project else []) + [root]:
        for name in README_NAMES:
            if (base / name).is_file():
                return base / name
    return None


def _the_pinned_project(root: Path) -> str:
    """The project directory the suite and the run's pin name, for a run no pack scaffolded; "" when none.

    Without it a README in the project directory was looked for at the
    workspace root only, and the release was held back for one it had.
    """
    try:
        from app.acceptance import suite

        where = suite.location(root)
        return where[0] if where else ""
    except Exception:  # noqa: BLE001
        return ""


def _what_a_project_with_no_pack_declares(root: Path) -> tuple[list[str], list[str], list[str]]:
    """(install, start, test) commands the harness itself knows of a project no pack covers. Only reads.

    The start command is the one the harness starts the product with, the test
    command the one the suite declares and the release has just run.
    """
    from app.acceptance import start_output, suite
    from app.stacks import contract

    install = [shlex.join(str(a) for a in argv) for argv in (contract.read(root) or {}).get("install") or []]
    started = start_output.command_for(root)
    declared = suite._command(root)  # noqa: SLF001 - the suite's own reading of its declaration
    return install, [shlex.join(started[0])] if started else [], [shlex.join(declared[0])] if declared else []


_A_FENCED_BLOCK_OF_A_README = re.compile(r"^[ \t]*(```|~~~)[^\n]*\n(.*?)^[ \t]*\1[ \t]*$", re.M | re.S)


def _the_commands_shown(text: str) -> str:
    """What the README shows as commands: the inside of its fenced blocks, not its prose.

    A README whose title said the product is "started by `start.sh`" counted as saying how to run it, so no Running or
    Testing section was added and a stranger found no line that starts the product (LF.2095).
    """
    return "\n".join(match.group(2) for match in _A_FENCED_BLOCK_OF_A_README.finditer(text or ""))


def _ways_to_run(root: Path, project: str, pack: object | None) -> list[str]:
    ways = ["start.sh"]
    if pack is not None:
        ways += [shlex.join(argv) for argv in getattr(pack, "install", ()) or ()]
        ways += [shlex.join(getattr(pack, name, ()) or ()) for name in ("unit_test", "acceptance_test")]
        ways += [Path(e).name for e in (getattr(pack, "entrypoints", ()) or ()) if e]
        if getattr(pack, "entrypoint", ""):
            ways.append(Path(pack.entrypoint).name)
    else:
        from app.acceptance.interface_contract import the_locked_contract

        install, start, test = _what_a_project_with_no_pack_declares(root)
        ways += start
        # A service nobody can say how to start is not told how to run by the command of its tests.
        if start or not any(c.kind == "http" for c in the_locked_contract(root)):
            ways += [*install, *test]
    return [w for w in dict.fromkeys(ways) if w.strip()]


def _the_product_s_documents(root: Path, project: str) -> str:
    texts = []
    for base in dict.fromkeys(([root / project] if project else []) + [root]):
        readmes = [base / n for n in README_NAMES]
        for path in [*readmes, *sorted((base / "docs").glob("**/*.md"))]:
            # The harness's documents by their path under `docs/`: matched on the
            # whole path, a project called `book-reviews` had every document left out.
            within = path.relative_to(base / "docs").as_posix() if path not in readmes else ""
            if path.is_file() and not any(part in within for part in _THE_HARNESS_S_DOCS):
                try:
                    texts.append(path.read_text(encoding="utf-8", errors="replace"))
                except OSError:
                    continue
    return "\n".join(texts)


def _a_block_runs_something(text: str, root: Path) -> bool:
    """Whether a block of the README holds a line that could start the product: not a request, an answer, or the install and test commands the harness wrote."""
    install, _, test = _what_a_project_with_no_pack_declares(root)
    lines = [line for block in _A_FENCED_BLOCK.findall(text) for line in block.splitlines()]
    lines += _AN_INDENTED_LINE.findall(_A_FENCED_BLOCK.sub("", text))
    return any(line.strip() and not _NOT_A_WAY_TO_RUN.match(line.strip()) and line.strip() not in {*install, *test}
               for line in lines)


def _shows_how_to_use_it(text: str, *names: str) -> bool:
    """Whether a block of the README uses the library by one of its names: imports it, or calls through it."""
    blocks = "\n".join([*_A_FENCED_BLOCK.findall(text), *_AN_INDENTED_LINE.findall(_A_FENCED_BLOCK.sub("", text))])
    for name in {n for n in names if n}:
        named = re.escape(name)
        if re.search(rf"\b(?:import|from|use|require|using|extern\s+crate)\b[^\n]*['\"]?\b{named}\b|\b{named}(?:\.|::)\w+\s*\(",
                     blocks):
            return True
    return False


def _shape(path: str) -> str:
    return _A_PARAMETER.sub("{}", path.rstrip("/") or "/")


def _routes_not_named(documents: str, routes: list[tuple[str, str]]) -> list[str]:
    # A path written with its trailing slash (`/items/`) is the same route the
    # contract's shape names without it.
    lines = [(line.upper(), _A_TRAILING_SLASH.sub("", _shape(line))) for line in documents.splitlines()]
    missing = []
    for method, path in routes:
        shaped = _shape(path)
        named = any(re.search(rf"\b{method}\b", upper) and re.search(re.escape(shaped) + r"(?![\w/{])", shaped_line)
                    for upper, shaped_line in lines)
        if not named:
            missing.append(f"{method} {path}")
    return missing


_A_HEADING = re.compile(r"^(#{1,6})[ \t]+\S")
_A_FENCE_OF_A_README = re.compile(r"^[ \t]*(`{3,}|~{3,})")


def _the_outline(text: str) -> list[tuple[int, str, int]]:
    """Each non-blank line as (line index, kind, heading level): kind "heading", or "text" (a block's lines included)."""
    outline: list[tuple[int, str, int]] = []
    fence = ""
    for index, line in enumerate(text.splitlines()):
        opened = _A_FENCE_OF_A_README.match(line)
        if fence:
            if opened and opened.group(1)[0] == fence[0] and len(opened.group(1)) >= len(fence) \
                    and not line.strip()[len(opened.group(1)):].strip():
                fence = ""
            outline.append((index, "text", 0))
            continue
        if opened:
            fence = opened.group(1)
            outline.append((index, "text", 0))
        elif heading := _A_HEADING.match(line):
            outline.append((index, "heading", len(heading.group(1))))
        elif line.strip():
            outline.append((index, "text", 0))
    return outline


def _what_is_malformed(text: str) -> tuple[bool, set[int], set[int]]:
    """(no title at the top, the empty sections' heading lines, the lines that introduce nothing).

    A section is empty when the next non-blank line is a heading of its own level or above, or the file ends. A line
    ending in a colon introduces nothing when a heading or the end of the file follows it.
    """
    outline = _the_outline(text)
    lines = text.splitlines()
    untitled = not outline or not (outline[0][1] == "heading" and outline[0][2] == 1)
    empty, dangling = set(), set()
    for position, (index, kind, level) in enumerate(outline):
        after = outline[position + 1] if position + 1 < len(outline) else None
        ends_here = after is None or (after[1] == "heading")
        if kind == "heading" and level >= 2 and (after is None or (after[1] == "heading" and after[2] <= level)):
            empty.add(index)
        elif kind == "text" and ends_here and lines[index].rstrip().endswith(":") \
                and not _A_FENCE_OF_A_README.match(lines[index]):
            dangling.add(index)
    return untitled, empty, dangling


def structure_problems(text: str) -> list[str]:
    """What is wrong with a Markdown README's shape, in words; [] when it is sound. Reads only the text.

    Measured on four of five delivered products: the README began mid-document (no title, no overview), sections were
    empty headings, and a line such as "Install test dependencies:" ran straight into the next heading - and the
    handoff was scored whole, because no check read the shape.
    """
    untitled, empty, dangling = _what_is_malformed(text)
    lines = text.splitlines()
    problems = []
    if untitled:
        problems.append("it does not open with a `# ` title")
    if empty:
        problems.append("these sections are empty: " + ", ".join(f"`{lines[i].strip()}`" for i in sorted(empty)[:6]))
    if dangling:
        problems.append("these lines introduce something that is not there: "
                        + ", ".join(f"`{lines[i].strip()[:80]}`" for i in sorted(dangling)[:6]))
    return problems


#: The longest overview the README is given when its top is rebuilt.
MOST_OVERVIEW_CHARACTERS = 600


def _the_overview(root: Path) -> str:
    """The first paragraph of the specification's Product Scope, at most `MOST_OVERVIEW_CHARACTERS` cut at a sentence;
    "" when there is none. The reviewed specification says what the product is in the product's own terms; the brief is
    the customer's request, written in the first person."""
    try:
        text = (root / "docs" / "technical_specification.md").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""
    section = re.search(r"^## Product Scope\s*$(.*?)(?=^#{1,2} |\Z)", text, re.MULTILINE | re.DOTALL)
    paragraph = next((p for p in re.split(r"\n\s*\n", section.group(1) if section else "") if p.strip()), "")
    said = " ".join(paragraph.split())
    if len(said) <= MOST_OVERVIEW_CHARACTERS:
        return said
    cut = said[:MOST_OVERVIEW_CHARACTERS]
    end = max(cut.rfind(". "), cut.rfind("; "))
    return cut[:end + 1] if end > 0 else ""


def _the_title(root: Path, record: dict, project: str) -> str:
    """The product's name as the harness holds it: the setup's record, else the intake's own title, else the project."""
    if record.get("title"):
        return str(record["title"])
    try:
        first = (root / "docs" / "product_intake.md").read_text(encoding="utf-8", errors="replace").splitlines()[0]
        named = re.match(r"^#\s+[^—\-:]*[—\-:]\s*(.+)$", first)
        if named:
            return named.group(1).strip()
    except (OSError, IndexError):
        pass
    return project or root.name


def repair_the_readme(repo_root: str | Path) -> list[str]:
    """Put a Markdown README's shape right; the files written. A quality fix, always on; never raises.

    A README without its top gets a `# ` title and an overview from what the harness holds (`_the_title`,
    `_the_overview`); empty sections and lines that introduce nothing are removed. Nothing else is touched.
    """
    try:
        from app.stacks import contract

        root = Path(repo_root)
        found = contract.the_pack(root)
        record = (found[1] if found else contract.read(root)) or {}
        project = str(record.get("project") or "") or _the_pinned_project(root)
        readme = _the_readme(root, project)
        if readme is None or readme.suffix.lower() != ".md":
            return []
        before = readme.read_text(encoding="utf-8", errors="replace")
        text = before
        for _ in range(8):
            untitled, empty, dangling = _what_is_malformed(text)
            if not (empty or dangling):
                break
            lines = text.splitlines()
            # Each line taken out takes the blank line after it, so no gap of two is left where it was.
            out = empty | dangling | {i + 1 for i in empty | dangling if i + 1 < len(lines) and not lines[i + 1].strip()}
            text = "\n".join(line for i, line in enumerate(lines) if i not in out) + "\n"
        if _what_is_malformed(text)[0]:
            outline = _the_outline(text)
            opens_with_prose = bool(outline) and outline[0][1] == "text" and not re.match(
                r"^\s*(?:[-*+|>]|\d+[.)]|`{3}|~{3})", text.splitlines()[outline[0][0]])
            overview = "" if opens_with_prose else _the_overview(root)
            text = f"# {_the_title(root, record, project)}\n\n" + (f"{overview}\n\n" if overview else "") \
                + text.lstrip("\n")
        if text.strip() == before.strip():
            return []
        readme.write_text(text.rstrip("\n") + "\n", encoding="utf-8")
        logger.info("Put the README's shape right: %s", "; ".join(structure_problems(before)))
        return [readme.relative_to(root).as_posix()]
    except Exception:  # noqa: BLE001 - the release goes on with the README as it was
        logger.warning("Could not put the README's shape right", exc_info=True)
        return []


def what_the_handoff_lacks(repo_root: str | Path) -> list[str]:
    """What the release is missing of the product's documentation; [] when off or complete. Never raises."""
    if not enabled():
        return []
    try:
        from app.acceptance.interface_contract import the_locked_contract
        from app.stacks import contract

        root = Path(repo_root)
        found = contract.the_pack(root)
        pack, record = found if found else (None, contract.read(root) or {})
        project = str((record or {}).get("project") or "") or _the_pinned_project(root)
        readme = _the_readme(root, project)
        if readme is None:
            return ["The project has no README: someone who did not write it cannot tell how to install, "
                    "run or test it. Write one in the project directory with those commands."]
        lacks = []
        text = readme.read_text(encoding="utf-8", errors="replace")
        ways = _ways_to_run(root, project, pack)
        if getattr(pack, "kind", "") == "library":
            # A library is not started: its user imports it, so its README says how - an example that uses it by name
            # (OR.5). Measured on one release: the README held only how to install and test it.
            from app.stacks import package_on_disk, python_package_name

            recorded = str((record or {}).get("package") or "")
            held = package_on_disk(root, project, recorded or (python_package_name(project) if project else "")) \
                if getattr(pack, "language", "") == "python" else ""
            if not _shows_how_to_use_it(text, recorded, project, python_package_name(project) if project else "", held):
                lacks.append(f"`{readme.relative_to(root).as_posix()}` says nowhere how to use the library: show an "
                             "example that imports it by its name and calls its public interface.")
        if not any(way in text for way in ways) and not (pack is None and _a_block_runs_something(text, root)):
            # With no pack `start.sh` is only what a README may name: not offered as the product's when it has none.
            shown = [w for w in ways if pack is not None or w != "start.sh" or (root / project / w).is_file()]
            lacks.append(f"`{readme.relative_to(root).as_posix()}` says nowhere how to run the product: name the "
                         "commands that install, start and test it" + (f" (here: {', '.join(shown[:4])})" if shown else "") + ".")
        shaped = structure_problems(text) if readme.suffix.lower() == ".md" else []
        if shaped:
            lacks.append(f"`{readme.relative_to(root).as_posix()}` is not whole: " + "; ".join(shaped)
                         + ". Give it a title and an overview at the top, and fill or remove each empty section.")
        routes = list(dict.fromkeys((c.method, c.path) for c in the_locked_contract(root) if c.kind == "http"))
        missing = _routes_not_named(_the_product_s_documents(root, project), routes)
        if missing:
            lacks.append("No document of the product summarises these routes it serves (method and path on one "
                         "line, with what each takes and returns): " + ", ".join(missing[:12])
                         + (f" and {len(missing) - 12} more" if len(missing) > 12 else "") + ".")
        return lacks
    except Exception:  # noqa: BLE001 - a release is not held back by a check that could not run
        logger.warning("Could not check the product's documentation", exc_info=True)
        return []


def _the_pack_s_start(pack: Any, base: Path | None = None) -> list[str]:
    """How the pack starts the product when it has no start script: its kept `start` script, or nothing.

    A browser pack that keeps no `start` script still ships a project whose `package.json` has one (a dev server):
    measured on one React release, the README said how to install and test the page and not how to start it, and
    the stranger replay refused the release for it (LF.1953). The project's own `start` script counts.
    """
    scripts = getattr(pack, "kept_scripts", None) or {}
    if isinstance(scripts, dict) and scripts.get("start"):
        return ["npm start"] if str(getattr(pack, "language", "")) in ("javascript", "typescript") else []
    if base is not None and str(getattr(pack, "language", "")) in ("javascript", "typescript"):
        try:
            own = json.loads((base / "package.json").read_text(encoding="utf-8")).get("scripts") or {}
        except (OSError, ValueError, AttributeError):
            own = {}
        if isinstance(own, dict) and own.get("start"):
            return ["npm start"]
    return []


def _the_running_and_testing_sections(where: str, commands: list[str], install: list[str], test: list[str]) -> str:
    """Install and start in one section, the start on its own line said to keep running, and the tests apart.

    One fence holding the start and then the tests could not run as written: the start never returns (HR2.PR.2).
    """
    installing = [c for c in commands if c in install]
    testing = [c for c in commands if c in test and c not in installing]
    starting = [c for c in commands if c not in installing and c not in testing]
    out = ""
    if installing or starting:
        out += f"\n## Running it\n\n{where}\n\n"
        if installing:
            out += "```sh\n" + "\n".join(installing) + "\n```\n\n"
        if starting:
            out += ("Then start it; it stays running until you stop it (Ctrl-C):\n\n"
                    "```sh\n" + "\n".join(starting) + "\n```\n")
    if testing:
        # Only a product that stays running needs a second terminal for its tests; a command-line tool does not.
        when = " In another terminal while it runs (the acceptance tests need it):" if starting else ""
        out += f"\n## Testing it\n\n{where}{when}\n\n" "```sh\n" + "\n".join(testing) + "\n```\n"
    return out


#: The most command lines of the contract the README shows as examples of use.
MOST_COMMANDS_SHOWN = 8


#: A command or call line of the specification's Interface Contract: `- AC-3 command textkit.slugify(text='x') -> 'x'`.
#: Any criterion id before it: `AC-3`, `AC-CLI-1`, `CR-2` (measured on one release: `AC-CLI-1` matched nothing).
_A_CONTRACT_COMMAND = re.compile(
    r"^\s*[-*]\s*(?:[A-Z]{2,}(?:-[A-Z0-9]+)+\s+)?command\s+(.+?)\s+->\s+(.+?)\s*$", re.IGNORECASE)
#: Or a call written as itself, with no `command` word: `- AC-6 textkit.slugify('Hello, World!') -> 'hello-world'`.
#: Measured on one release: a library's contract was all such lines, none matched, and its README never said how to
#: call it (handoff 0.833).
_A_CONTRACT_CALL = re.compile(
    r"^\s*[-*]\s*(?:[A-Z]{2,}(?:-[A-Z0-9]+)+\s+)?([A-Za-z_][\w.]*\(.*\))\s+->\s+(.+?)\s*$")


def _the_specified_commands(root: Path | None) -> list[str]:
    """Each command or call the specification's Interface Contract lists, with what it gives, as `call  # -> result`."""
    try:
        text = (Path(root) / "docs" / "technical_specification.md").read_text(encoding="utf-8", errors="replace")
    except (OSError, TypeError):
        return []
    section = re.search(r"^## Interface Contract\s*$(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    found = []
    for line in (section.group(1) if section else "").splitlines():
        if match := _A_CONTRACT_COMMAND.match(line) or _A_CONTRACT_CALL.match(line):
            found.append(f"{match.group(1)}  # -> {match.group(2)}")
    return found


#: What an example says it gives when it is a failure: `  # -> exit 2`, `  # -> raises ValueError`.
_AN_EXIT_THAT_FAILS = re.compile(r"#\s*->\s*exit\s+[1-9]", re.I)
_A_RAISE = re.compile(r"#\s*->\s*(?:raises?|throws?)\b", re.I)
#: A word of a command that names a file: a path ending in an extension (`export.csv`, `data/in.json`).
_A_FILE_ARGUMENT = re.compile(r"[\w./-]*\w\.[A-Za-z][A-Za-z0-9]{0,7}")


def _names_a_file_not_shipped(example: str, places: list[Path]) -> bool:
    """Whether a command example names, as an argument, a file none of `places` holds.

    Measured on one release: its "Using it" block ran the tool on eight files the contract's own tests make for
    themselves (`python -m <tool> export.csv`); none ships, so not one example ran as written.
    """
    try:
        words = shlex.split(example.split("  # ->")[0])
    except ValueError:
        return False
    for before, word in zip(words, words[1:]):
        if before == "-m" or word.startswith("-") or "://" in word or "=" in word \
                or not _A_FILE_ARGUMENT.fullmatch(word):
            continue
        if not any((place / word).exists() for place in places):
            return True
    return False


def _tidied(example: str) -> str:
    """An example as code, or "" when it is not: a call cut out of a sentence keeps half a pair of backticks.

    Measured on one library release: the contract wrote several calls on one line (`call \`f("a")\` -> \`"a"\`; call
    ...`), and the README's examples ran on into the sentence after the first. What a call gives ends where its
    backtick does; a call with a stray backtick is left out.
    """
    call, _, gives = example.partition("  # -> ")
    if "`" in call:
        return ""
    if quoted := re.match(r"`([^`]+)`", gives):
        gives = quoted.group(1)
    elif "`" in gives:
        gives = gives.split("`", 1)[0].rstrip(" ;,")
    return f"{call}  # -> {gives}" if gives else call


def _the_using_section(text: str, locked: list, root: Path | None = None, base: Path | None = None) -> str:
    """For a product used by command or call (a command-line tool, a library): its contract's own commands, as
    examples; "" otherwise.

    A tool has no start script, so the README said how to install and test it and never how to use it (measured on
    the first release with LF.715). Its locked contract holds exactly that, one line per command. A library's calls
    are not locked as commands, so its README said nothing of how to call it (measured on one release): those come
    from the specification's own Interface Contract.
    """
    places = [p for p in dict.fromkeys([base, root]) if p is not None]

    def shipped(command: str, succeeds: bool) -> bool:
        # A run said to succeed on a file the product does not ship is not true as written; one said to fail on a
        # missing file is the point of it.
        return not (places and succeeds and _names_a_file_not_shipped(command, places))

    # Only what succeeds is an example of use (LF.2154): measured on two command-line releases, the section listed
    # only refusals (a missing file, a bad option), as every success named a file the product does not ship.
    calls = [_a_call_as_an_example(c) for c in locked if c.kind == "call" and not c.raises]
    commands = ([c.command for c in locked if c.kind == "command" and c.command and not c.exit_code
                 and shipped(c.command, True)]
                + calls
                or [c for c in _the_specified_commands(root)
                    if not _AN_EXIT_THAT_FAILS.search(c) and not _A_RAISE.search(c) and shipped(c, True)])
    commands = [c for c in (_tidied(c) for c in commands) if c]
    commands = [c for c in dict.fromkeys(commands) if c.split("  # ->")[0] not in text][:MOST_COMMANDS_SHOWN]
    if not commands:
        return ""
    # A library's calls are code of its language, not a shell's.
    fence = "```" if calls else "```sh"
    return f"\n## Using it\n\nExamples of each way it is used:\n\n{fence}\n" + "\n".join(commands) + "\n```\n"


def _a_call_as_an_example(check: Any) -> str:
    """A library's call line as the README shows it: its import, the call, and what it gives.

    Measured on one library release: its contract was written `AC-1 import textkit; textkit.slugify('Hello, World!')
    -> 'hello-world'`, no example was read from it, and its README said how to install and test it, never how to call
    it (OR.5). The locked contract reads such lines as calls (`app.acceptance.contract_calls`).
    """
    gives = (f"raises {check.raises}" if check.raises else check.returns) or "works"
    if not check.call:
        return f"{check.imports}  # -> {gives}"
    return (f"{check.imports}; " if check.imports else "") + f"{check.call}  # -> {gives}"


#: A Configuration entry of the specification: `- variable: PORT; type: ...; default: 8000; description: ...`.
_A_VARIABLE = re.compile(r"^\s*[-*]\s*variable:\s*`?([A-Za-z_][A-Za-z0-9_]*)`?\s*;(.*)$", re.IGNORECASE)
#: The same entry written in prose: `- Environment Variable: PORT (number) - The port it listens on. Default: 3000.`
#: Measured on four of eleven releases: the specification wrote this form, and the README named no setting.
#: Or with a full stop after it: `- Environment Variable: PORT (default: 3000). Used by the server.` - measured on one
#: release, that form matched nothing and the README named no setting.
_A_VARIABLE_IN_WORDS = re.compile(
    r"^\s*[-*]\s*(?i:environment\s+)?(?i:variable):\s*`?([A-Z][A-Z0-9_]*)`?\s*(?:\(([^)]*)\))?\s*[-\u2013\u2014:.]\s*(.*)$")
#: Or the name first and the variable said last: `- PORT: The port it listens on. Default: 3000. Environment variable: PORT.`
#: - measured on one release, the README named no setting.
_A_NAMED_VARIABLE = re.compile(
    r"^\s*[-*]\s*`?([A-Z][A-Z0-9_]*)`?\s*:\s*(.*?)\s*(?i:environment\s+variable)\s*:\s*`?\1`?\.?\s*$")
#: Any other phrasing: a line that calls an upper-case name an environment variable or a setting. Three forms were
#: added one release at a time (LF.756, LF.797, LF.809); this reads the next one without a fourth.
_ANY_NAMED_SETTING = re.compile(r"(?<![\w`.])`?([A-Z][A-Z0-9]*_[A-Z0-9_]+|[A-Z]{3,}[A-Z0-9]*)`?(?![\w])")
#: A bullet of the Configuration section that opens with an upper-case name and a dash or colon: `- DATA_DIR - the
#: directory holding the file; defaulting to "data"`. Under that heading it is a setting though no word calls it one;
#: measured on three releases, the line was read for no variable and the README named no setting.
_A_LEADING_NAME = re.compile(r"^\s*[-*]\s*`?([A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+|[A-Z]{3,})`?\s*[-:\u2013\u2014]\s*(\S.*)$")
_ITS_STATED_DEFAULT = re.compile(r"\bdefault(?:s|ing)?(?:\s+to|\s*:)\s*[`\"']?([^\s`\"';,]+)", re.IGNORECASE)
_CALLED_A_SETTING = re.compile(r"\b(?:environment(?:\s+variable)?|env(?:\s+var(?:iable)?)?|variable|setting)\b", re.I)
_ITS_DEFAULT = re.compile(r"\bDefault(?:s to)?:?\s*(.+?)(?:\.\s|\.?$)", re.IGNORECASE)
#: The words a setting's line opens with that say what kind of setting it is, not what it sets.
_ITS_KIND_WORDS = re.compile(
    r"^(?:(?:an?\s+)?(?:environment\s+variable|env\s+var(?:iable)?|required|optional|no\s+default|string|integer|"
    r"number|boolean)\s*[,;.]?\s*)+", re.IGNORECASE)


#: A sentence made only of the words that say what kind of setting it is.
_A_KIND_SENTENCE = re.compile(
    r"^\s*(?:(?:an?\s+)?(?:environment\s+variable|env\s+var(?:iable)?|required|optional|no\s+default)\s*[,;]?\s*)+\.\s+",
    re.IGNORECASE)


def _the_configuration(root: Path) -> list[tuple[str, str, str]]:
    """(name, default, what it sets) for each variable the specification's Configuration section lists, uncut: the
    table's cells are made whole or left out where they are written (`_a_clean_row`, LF.2154)."""
    try:
        text = (root / "docs" / "technical_specification.md").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    section = re.search(r"^## Configuration\s*$(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    found: list[tuple[str, str, str]] = []
    for line in (section.group(1) if section else "").splitlines():
        match = _A_VARIABLE.match(line)
        if not match:
            if (leading := _A_LEADING_NAME.match(line)) and not _A_NAMED_VARIABLE.match(line):
                rest = leading.group(2)
                default = _ITS_STATED_DEFAULT.search(rest)
                # A leading sentence that only says what kind of setting it is ("environment variable, required, no
                # default.") is no description: cut at "default" it left "environment variable, required, no".
                rest = _A_KIND_SENTENCE.sub("", rest, count=1) or rest
                meaning = re.split(r";|\s+(?:and\s+)?default(?:s|ing)?\b", rest, maxsplit=1, flags=re.I)[0]
                found.append((leading.group(1), (default.group(1).rstrip(".") if default else "").replace("|", "/"),
                              " ".join(meaning.split()).rstrip(" .:").replace("|", "/")))
                continue
            if not _A_NAMED_VARIABLE.match(line) and not _A_VARIABLE_IN_WORDS.match(line) \
                    and line.lstrip().startswith(("-", "*")) and _CALLED_A_SETTING.search(line):
                token = _ANY_NAMED_SETTING.search(line)
                if token and token.group(1) not in {name for name, _, _ in found}:
                    rest = line.lstrip(" -*").replace(token.group(0), "", 1).strip(" :-\u2013\u2014")
                    # Its leading kind words are no meaning: "environment variable, required, no default. Must be
                    # set to ..." gave the meaning ", required, no" (LF.2154).
                    rest = _ITS_KIND_WORDS.sub("", rest)
                    default = _ITS_DEFAULT.search(rest)
                    meaning = rest[:default.start()] if default else rest
                    meaning = re.sub(r"\(?\s*(?:environment\s+variable|env\s+var(?:iable)?)\s*\)?\s*[:.-]?", "", meaning, flags=re.I)
                    found.append((token.group(1),
                                  (default.group(1).strip(" '\"`") if default else "").replace("|", "/"),
                                  " ".join(meaning.split()).rstrip(" .:").replace("|", "/")))
                continue
            if named := _A_NAMED_VARIABLE.match(line):
                rest = named.group(2)
                default = _ITS_DEFAULT.search(rest)
                meaning = rest[:default.start()] if default else rest
                found.append((named.group(1), (default.group(1).strip(" '\"`") if default else "").replace("|", "/"),
                              " ".join(meaning.split()).rstrip(" .").replace("|", "/")))
                continue
            if words := _A_VARIABLE_IN_WORDS.match(line):
                rest = words.group(3)
                default = _ITS_DEFAULT.search(rest)
                meaning = rest[:default.start()] if default else rest
                default = default or _ITS_DEFAULT.search(words.group(2) or "")
                meaning = re.split(r"\s+Used by:", meaning)[0]
                found.append((words.group(1), (default.group(1).strip(" '\"`") if default else "").replace("|", "/"),
                              " ".join(meaning.split()).rstrip(" .").replace("|", "/")))
            continue
        fields = {}
        for part in match.group(2).split(";"):
            key, _, value = part.partition(":")
            fields[key.strip().lower()] = " ".join(value.split()).replace("|", "/")
        default = re.sub(r"\s*\(.*?\)", "", fields.get("default", ""))
        found.append((match.group(1), default, fields.get("description", "")))
    return list(dict.fromkeys(found))


#: A shell default in a start script: `${PORT:-8000}`, `${DATA_DIR:-data}`.
_A_SHELL_DEFAULT = re.compile(r"\$\{([A-Z][A-Z0-9_]*):-([^}]*)\}")


def _what_the_start_script_reads(base: Path) -> list[tuple[str, str, str]]:
    """(name, default, "") for each variable `start.sh` reads with a default; [] with no start script."""
    try:
        text = (base / "start.sh").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    return list(dict.fromkeys((name, default.strip().strip("\"'"), "read by `start.sh`")
                              for name, default in _A_SHELL_DEFAULT.findall(text)))


#: Files that say what a product is, not what it reads.
_PROSE = {".md", ".rst", ".txt", ".adoc", ".lock", ".map", ".svg", ".csv"}


def _what_the_product_reads(base: Path, names: list[str]) -> set[str] | None:
    """Those of `names` the product's own files read as a setting; None when it has no file to read (then no name is
    left out). Read as a setting: on a line that names the environment (`process.env`, `os.environ`, `getenv`, `ENV`),
    quoted as a key (`"PORT"`), or expanded by a shell (`$PORT`, `${PORT:-8000}`). Its tests and documents do not count.
    """
    from app.analysis.file_kinds import is_test

    wanted = {name for name in names if name}
    if not wanted:
        return set()
    patterns = {name: re.compile(rf"(?<!\w){re.escape(name)}(?!\w)") for name in wanted}
    read: set[str] = set()
    seen_any = False
    try:
        for path in sorted(base.rglob("*")):
            relative = path.relative_to(base)
            if not path.is_file() or set(relative.parts) & _NOT_SOURCE or any(p.startswith(".") for p in relative.parts) \
                    or path.suffix.lower() in _PROSE or relative.parts[0] in ("acceptance", "tests", "test", "docs") \
                    or is_test(relative.as_posix()) or path.name.endswith("-lock.json") or path.stat().st_size > 400_000:
                continue
            seen_any = True
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
                for name in wanted - read:
                    found = patterns[name].search(line)
                    if found and (re.search(r"env", line, re.I) or re.search(
                            rf"[\"']{re.escape(name)}[\"']|\$\{{?{re.escape(name)}\b", line)):
                        read.add(name)
                if read == wanted:
                    return read
    except OSError:
        return None
    return read if seen_any else None


#: The release notes on what the start file was given (LF.2128); `completion_verdict` reads them as notes.
START_DEFAULTS_ADDED = "At release `start.sh` was given the defaults the packs' start files have:"
START_IS_NOT_A_SHELL_SCRIPT = "At release `start.sh` was not given a default, as it is not a shell script:"
#: Where those notes are kept, so a release held back and run again still names them.
_START_DEFAULTS_RECORD = ".harness/start-defaults.json"
#: The shells `sh start.sh` stands in for: a start file whose first line names another program is not one of theirs.
_SHELLS = {"sh", "bash", "dash", "ash", "ksh", "mksh", "zsh", "busybox"}
#: Lines a start file begins with that come before its defaults: a comment, a shell option, a move to its own folder.
_A_LEADING_LINE = re.compile(r"^\s*(?:#.*|set(?:\s+[-+][A-Za-z]+|\s+-o\s+\w+)+|cd\s+\S*\$\(\s*dirname\b[^&;]*)?\s*$")


#: Put before a start file's own command when the project has a virtual environment and the file names none.
_ON_ITS_OWN_PYTHON = 'if [ -x .venv/bin/python ]; then PATH="$PWD/.venv/bin:$PATH"; export PATH; fi\n'
#: A program a virtual environment provides, on a line that is not a comment.
_A_PYTHON_PROGRAM = re.compile(r"(?m)^[^#\n]*?(?<![\w./-])(?:python3?|uvicorn|gunicorn|flask)(?![\w./-])")


def _needs_its_own_python(base: Path, text: str) -> bool:
    """Whether `text` starts a Python program by its bare name while the project keeps its packages in `.venv`.

    Measured on one run: the README said `python app.py`, the start file was written as that, and the release's own
    start passed - the sandbox puts the virtual environment on the path. Started anywhere else it ran the system's
    Python, which had none of the product's packages: every hidden test failed, on a delivered product.
    """
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    return ((base / ".venv" / "bin" / "python").exists() and bool(_A_PYTHON_PROGRAM.search(code))
            and not re.search(r"\.venv\b|\bactivate\b", code))


def _gives_a_default(text: str, name: str) -> bool:
    """Whether the start script sets `name` itself or handles its absence: `${NAME:-x}`, `${NAME:=x}`, `NAME=x`,
    `export NAME=x`, `[ -z "$NAME" ]` (comment lines aside).

    An empty default (`${NAME:-}`) gives nothing, and a check that stops the start gives none either. Measured on a
    delivered product: its start file said "DATA_DIR is not set" and exited, the check was read as handling it, and the
    README's own start line failed for a stranger at release.
    """
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    n = re.escape(name)
    if re.search(rf"\$\{{{n}:?[-=](?!\}})", code):
        return True
    assigned = re.sub(rf"(?<![\w${{]){n}=[\"']?\$(?:{n}\b|\{{{n}(?::?-)?\}})[\"']?", "", code)
    if re.search(rf"(?<![\w${{]){n}=(?!=)", assigned):
        return True
    return any(not _stops_the_start(code[check.start():])
               for check in re.finditer(rf"-[zn]\s+[\"']?\$\{{?{n}\b", code))


def _stops_the_start(check: str) -> bool:
    """Whether the shell code from a check on ends the script with a failure: to the `fi` of a check that opens an
    `if`, else on the check's own line, and the lines of a `{ ... }` it opens."""
    line, _, rest = check.partition("\n")
    block = line
    if re.search(r"\bthen\b", line) or re.match(r"\s*then\b", rest):
        block = re.split(r"(?m)(?:^|;)\s*fi\b", check, maxsplit=1)[0]
    elif line.count("{") > line.count("}"):
        block = re.split(r"(?m)^\s*\}", check, maxsplit=1)[0]
    return re.search(r"\bexit\s+[1-9]", block) is not None


def _asked_to_refuse_without(root: Path, name: str) -> bool:
    """Whether a criterion or the locked interface says the start fails without `name`: a default would break it."""
    from app.acceptance import suite
    from app.acceptance.interface_contract import the_locked_contract

    asked = [*(str(getattr(c, "text", "") or "") for c in suite.criteria(root) or []),
             *(check.line for check in the_locked_contract(root))]
    return any(re.search(rf"\b{re.escape(name)}\b", line)
               and re.search(r"(?i)\b(?:unset|not set|missing|without|absent|no)\b", line)
               and re.search(r"(?i)\bexits?\b|\brefus|\bfails?\b|\bstops?\b", line)
               for text in asked for line in text.splitlines())


def _the_interpreter(first_line: str) -> str:
    """The program a start file's first line names (`#!/usr/bin/env node` -> `node`), or "" with no such line."""
    if not first_line.startswith("#!"):
        return ""
    words = first_line[2:].split()
    if words and Path(words[0]).name == "env":
        words = [word for word in words[1:] if not word.startswith("-") and "=" not in word]
    return Path(words[0]).name if words else ""


def default_what_the_start_reads(repo_root: str | Path) -> list[str]:
    """Give the project's own `start.sh` the packs' default for each setting the product reads and it gives none; the
    notes for the release. Idempotent; never raises.

    Measured on three releases that passed every hidden test: the stranger replay ran the README's `sh start.sh` with
    only `PORT` set, and the product's start stopped on "DATA_DIR environment variable is not set" - not deliverable.
    The brief names `DATA_DIR` and gives it no default. A pack's kept start file gives one (LF.2062); a start file the
    team wrote for a proven setup, or with no pack, did not. Here it is given the same lines, after its first comments,
    shell options and move to its own folder, so a variable given still wins. A start file that sets or checks the
    name itself is left as it is; a pack's own start file is never touched; one that is not a shell script is only
    named in a note.
    """
    notes: list[str] = []
    try:
        from app.stacks import contract
        from app.stacks.custom_setup import PROVEN_SETUP
        from app.stacks.packs._service import START_DEFAULTS

        root = Path(repo_root)
        found = contract.the_pack(root)
        pack, record = found if found else (None, contract.read(root) or {})
        if pack is not None and pack.name != PROVEN_SETUP and "start.sh" in (pack.files or {}):
            return []
        project = str((record or {}).get("project") or "") or _the_pinned_project(root)
        base = root / project if project else root
        start = base / "start.sh"
        if not start.is_file() or start.stat().st_size > 100_000:
            return []
        raw = start.read_bytes()
        if b"\0" in raw:
            return []
        text = raw.decode("utf-8", errors="replace")
        if _a_taken_back_start(root) == hashlib.sha256(raw).hexdigest():
            return []
        wanted = [name for name in START_DEFAULTS if not _gives_a_default(text, name)]
        read = _what_the_product_reads(base, wanted) if wanted else set()
        missing = [name for name in wanted if read and name in read and not _asked_to_refuse_without(root, name)]
        own_python = _needs_its_own_python(base, text)
        if not missing and not own_python:
            return []
        lines = text.splitlines(keepends=True)
        interpreter = _the_interpreter(lines[0].strip()) if lines else ""
        names = ", ".join(f"`{name}`" for name in missing)
        if interpreter and interpreter not in _SHELLS:
            notes.append(f"{START_IS_NOT_A_SHELL_SCRIPT} it runs with `{interpreter}`, and the product reads {names}, "
                         "which a start as the README describes may not give.")
        else:
            at = 1 if lines and lines[0].startswith("#!") else 0
            while at < len(lines) and _A_LEADING_LINE.match(lines[at]):
                at += 1
            if lines and not lines[-1].endswith("\n") and at == len(lines):
                lines[-1] += "\n"
            added = "".join(START_DEFAULTS[name] for name in missing)
            start.write_text("".join([*lines[:at], added, _ON_ITS_OWN_PYTHON if own_python else "", *lines[at:]]),
                             encoding="utf-8")
            if missing:
                shown = "; ".join(line for line in added.splitlines())
                notes.append(f"{START_DEFAULTS_ADDED} `{shown}`. The product reads {names}, and its own `start.sh` "
                             "gave none, so its README's start line, run as a stranger runs it, could stop without "
                             "them.")
            if own_python:
                notes.append(f"{START_DEFAULTS_ADDED} the project's own Python environment on its path. It names a "
                             "program the system's path gives without any of the product's packages.")
        record_path = root / _START_DEFAULTS_RECORD
        record_path.parent.mkdir(parents=True, exist_ok=True)
        record_path.write_text(json.dumps(notes), encoding="utf-8")
    except Exception as error:  # noqa: BLE001 - a start file left as it was is what the stranger replay then measures
        from app.observability.degraded import degraded

        degraded("release.start_defaults", error)
    return notes


#: The digest of the start file whose defaults were taken back, so the next release attempt does not add them again.
_TAKEN_BACK_RECORD = ".harness/start-defaults-taken-back"


def _a_taken_back_start(root: Path) -> str:
    try:
        return (root / _TAKEN_BACK_RECORD).read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def default_the_start_unless_a_test_breaks(repo_root: str | Path, unit_tests_failing: Callable[[], list[str]]) -> None:
    """`default_what_the_start_reads`, undone when the product's own unit tests, all passing before it, no longer do.

    Measured (M2.24): a default added for a setting only a leftover stub reads broke the product's own test of its
    start file; the harness kept its edit and set the test aside. The edit is the harness's and the test the
    product's, so the edit goes. The unit tests run only when the start file was changed. Never raises.
    """
    try:
        root = Path(repo_root)
        before = {path: path.read_bytes() for path in root.glob("*/start.sh")} | {
            path: path.read_bytes() for path in root.glob("start.sh")}
        default_what_the_start_reads(root)
        changed = {path: text for path, text in before.items() if path.read_bytes() != text}
        if not changed:
            return
        broken = unit_tests_failing()
        if not broken:
            return
        logger.warning("The defaults given to the start file are taken back: with them %s fail(s)", ", ".join(broken[:3]))
        for path, text in changed.items():
            path.write_bytes(text)
            (root / _TAKEN_BACK_RECORD).write_text(hashlib.sha256(text).hexdigest(), encoding="utf-8")
        (root / _START_DEFAULTS_RECORD).unlink(missing_ok=True)
    except Exception as error:  # noqa: BLE001 - the handoff goes on with the start file as it is
        from app.observability.degraded import degraded

        degraded("release.start_defaults_taken_back", error)


def what_the_start_was_given(repo_root: str | Path) -> list[str]:
    """The notes `give_a_service_its_start_file` and `default_what_the_start_reads` made in this run, on any release
    attempt, that still hold of the file that ships; [] when none.

    Measured on a delivered product: a later pass rewrote `start.sh` without the line, and the release still said it
    had been given."""
    given: list[str] = []
    root = Path(repo_root)
    for record in (_START_FILE_RECORD, _START_DEFAULTS_RECORD):
        try:
            notes = json.loads((Path(repo_root) / record).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        given += [str(note) for note in notes] if isinstance(notes, list) else []
    if not given:
        return given
    from app.stacks import contract

    project = str((contract.read(root) or {}).get("project") or "") or _the_pinned_project(root)
    try:
        start = (root / project / "start.sh").read_text(encoding="utf-8", errors="replace")
    except OSError:
        start = ""
    return [note for note in given if _still_given(note, start)]


def _still_given(note: str, start: str) -> bool:
    """Whether what a release note says `start.sh` was given is in the file as it ships."""
    if note.startswith(START_FILE_WRITTEN):
        return bool(start)
    if not note.startswith(START_DEFAULTS_ADDED):
        return True
    shown = re.match(r"\s*`([^`]+)`", note[len(START_DEFAULTS_ADDED):])
    lines = {line.strip() for line in start.splitlines()}
    return all(part.strip() in lines for part in shown.group(1).split("; ")) if shown else bool(start)


#: The release note on a start file the harness wrote (LF.2255); `completion_verdict` reads it as a note.
START_FILE_WRITTEN = "At release the service was given the `start.sh` every service the harness builds starts with:"
#: Where that note is kept, so a release held back and run again still names it.
_START_FILE_RECORD = ".harness/start-file-written.json"
#: Kinds of product whose service a start file starts: a service alone, or one behind its own page.
_KINDS_WITH_A_SERVICE = frozenset({"http_api", "fullstack"})
#: A README line that sets one of the settings every start the harness makes hands the service: an example value there
#: would override the one given (`PORT=9000 python -m app`, `export DATA_DIR=./data`).
_A_HARNESS_SETTING_LINE = re.compile(r"^(?:export\s+)?(?:PORT|HOST|DATA_DIR)=\S*$")
_HARNESS_SETTINGS_FIRST = re.compile(r"^(?:(?:PORT|HOST|DATA_DIR)=\S*\s+)+")
#: A port written out as a flag (`--port 8000`): kept as the default of the port given.
_A_PORT_FLAG = re.compile(r"(--port[= ])(\d+)\b")
#: Where one shell command ends and another begins: such a line is not given `exec`.
_MORE_THAN_ONE_COMMAND = re.compile(r"&&|\|\||[;|&]")


def _has_a_service(root: Path, pack: Any, record: dict[str, Any]) -> bool:
    """Whether the product is a service, by its setup's kind and the run's own; with neither, by a locked HTTP line."""
    from app.acceptance import start_output
    from app.acceptance.interface_contract import the_locked_contract

    kinds = {str(getattr(pack, "kind", "") or ""), str(record.get("product_kind") or "")} - {""}
    if kinds:
        return bool(kinds & _KINDS_WITH_A_SERVICE) and not start_output.has_nothing_to_start((pack, record))
    return any(c.kind == "http" for c in the_locked_contract(root))


def _as_a_start_file_s(lines: list[str]) -> str:
    """The README's start lines as the end of a start file: run from the project's own folder, with the port, interface
    and data folder the start is given; "" when they move to another folder or say nothing to run."""
    from app.acceptance import stranger_replay

    steps = stranger_replay._what_the_start_reads(lines)  # noqa: SLF001 - the replay's own reading of the lines
    if not lines or steps is None or any(kind == "cd" for kind, _ in steps):
        return ""
    line = _HARNESS_SETTINGS_FIRST.sub("", lines[-1])
    line = _A_PORT_FLAG.sub(lambda m: f'{m.group(1)}"${{PORT:-{m.group(2)}}}"', line)
    if not line.strip():
        return ""
    if not _MORE_THAN_ONE_COMMAND.search(line) and not line.startswith("exec "):
        line = f"exec {line}"
    return "\n".join([*(set_up for set_up in lines[:-1] if not _A_HARNESS_SETTING_LINE.match(set_up)), line])


def _the_start_command(root: Path, base: Path, project: str, pack: Any, record: dict[str, Any]) -> str:
    """The command that starts the product, for its start file: the README's own start line, else the one the harness
    starts it with (`start_output.command_for`); "" when neither is known."""
    from app.acceptance import start_output, stranger_replay

    started = start_output.command_for(root)
    readme = next((base / name for name in README_NAMES if (base / name).is_file()), None)
    if readme is not None:
        others: list[str] = []
        if pack is not None:
            commands = pack.commands(project, record.get("package"))
            others = [*(shlex.join(argv) for argv in commands["install"]),
                      shlex.join(commands["unit_test"]), shlex.join(commands["acceptance_test"])]
        lines = stranger_replay.the_start_lines(
            readme.read_text(encoding="utf-8", errors="replace"), [shlex.join(started[0])] if started else [], others,
            stranger_replay._names_in_the_tree(base))  # noqa: SLF001 - the replay's own listing of what ships
        command = _as_a_start_file_s(lines)
        if command:
            return command
    return f"exec {shlex.join(started[0])}" if started and started[1] == project else ""


def _the_readme_starts_it_with_it(base: Path) -> None:
    """Name `sh start.sh` in the project's Markdown README, so the stranger replay starts the product with the file."""
    readme = base / "README.md"
    if not readme.is_file():
        return
    text = readme.read_text(encoding="utf-8", errors="replace")
    if "start.sh" in _the_commands_shown(text):
        return
    readme.write_text(text.rstrip("\n") + "\n\n## Starting it with `start.sh`\n\n`start.sh` runs that start from the "
                      "project's own folder, with the port in `PORT`, the interface in `HOST` and the data under "
                      "`DATA_DIR` (made when missing, `data` by default):\n\n```sh\nsh start.sh\n```\n",
                      encoding="utf-8")


def give_a_service_its_start_file(repo_root: str | Path) -> list[str]:
    """Write `start.sh` into a service's project when it has none, from the pack's own start file or else from the
    product's own start line; the notes for the release. Idempotent; never raises.

    Every service the harness builds is started with `sh start.sh` in its project folder, with `PORT`, `HOST` and
    `DATA_DIR` set: a pack writes that file and keeps it. Measured on one customer-brief service the brief's words read
    as a page and its service, no pack fitted, and the proven setup had no start file; its README started it with
    `.venv/bin/python -m <package>`, the release's checks started it that way and passed, and it shipped with no
    `start.sh`, so every test that started it the harness's way failed at the start. Here such a project gets the
    packs' start file around its own start line, and its README names `sh start.sh`, so the stranger replay that follows
    starts the product with the file as written and holds the release when it does not start. A pack whose start file
    is not among the files it keeps gets its own back. A library, a command-line tool, a page with no service of its
    own, a pack that starts the product in another way, and a project that has a start file are left as they are.
    """
    notes: list[str] = []
    try:
        from app.stacks import contract
        from app.stacks.custom_setup import PROVEN_SETUP
        from app.stacks.packs._service import START_SCRIPT

        root = Path(repo_root)
        found = contract.the_pack(root)
        pack, record = found if found else (None, contract.read(root) or {})
        record = record or {}
        project = str(record.get("project") or "") or _the_pinned_project(root)
        base = root / project if project else root
        start = base / "start.sh"
        if not base.is_dir() or start.exists() or not _has_a_service(root, pack, record):
            return []
        if pack is not None and pack.name != PROVEN_SETUP:
            text = pack.render(project, str(record.get("title") or project), record.get("package")).get("start.sh")
            how = "the pack's own start file, which was missing"
        else:
            command = _the_start_command(root, base, project, pack, record)
            own = _ON_ITS_OWN_PYTHON if command and _needs_its_own_python(base, command) else ""
            text = START_SCRIPT % (own + command) if command else ""
            how = (f"the packs' start file around the product's own start, `{command.splitlines()[-1]}`"
                   if command else "")
        if not text:
            return []
        start.write_text(text, encoding="utf-8")
        start.chmod(0o755)
        _the_readme_starts_it_with_it(base)
        notes.append(f"{START_FILE_WRITTEN} {how}. The stranger replay starts the product with it.")
        record_path = root / _START_FILE_RECORD
        record_path.parent.mkdir(parents=True, exist_ok=True)
        record_path.write_text(json.dumps(notes), encoding="utf-8")
    except Exception as error:  # noqa: BLE001 - with no start file the release goes on as before
        from app.observability.degraded import degraded

        degraded("release.start_file", error)
    return notes


#: A comment that is the model reasoning to itself, not a note for the code's reader (the handoff score's own test).
_THINKING_ALOUD = re.compile(r"^(?:wait[,.]|actually,|hmm\b|let me\b|let's assume\b|i think\b|on second thought)", re.I)
#: Each language's whole-line comment, by file suffix: only these are ever removed.
_LINE_COMMENT = {".py": "#", ".rb": "#", **{s: "//" for s in (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".go",
                                                              ".rs", ".java", ".kt", ".cs", ".php")}}
#: A comment a tool reads: never removed.
_A_DIRECTIVE = re.compile(r"^(?:#!|#\s*-\*-|#\s*(?:type|noqa|pragma|pylint|fmt|mypy)\b|//\s*(?:go:|@ts-|eslint|prettier|#|nolint|\+build))")
_NOT_SOURCE = NOT_THE_PRODUCT | BUILT_BY_NAME | {"vendor", ".harness"}


def _python_comment_lines(text: str) -> set[int] | None:
    """The 0-based lines whose first token is a comment, or None when the file does not tokenize."""
    import io
    import tokenize

    lines = text.splitlines()
    try:
        return {tok.start[0] - 1 for tok in tokenize.generate_tokens(io.StringIO(text).readline)
                if tok.type == tokenize.COMMENT and not lines[tok.start[0] - 1][:tok.start[1]].strip()}
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return None


def remove_thinking_aloud(repo_root: str | Path) -> list[str]:
    """Remove each run of whole-line comments in which the model reasoned to itself; the files changed. Never raises.

    Two of eight scored products lost a handoff point to such a block in their unit tests ("Wait, pattern is ...
    So it returns ...", "Actually, in SQLite ..."), and sending the release back for comments would spend a round
    of the sprint. A comment changes nothing a program does, so the block is removed here, whole: the lines around
    the matched one are the same reasoning. Only whole-line comments of the file's own language, never one a tool
    reads, never in a file the harness owns (the locked suite, the kept setup); Python is tokenized first, so a
    line inside a string is never taken for a comment.
    """
    changed: list[str] = []
    try:
        from app.stacks import contract

        root = Path(repo_root)
        for path in sorted(root.rglob("*")):
            marker = _LINE_COMMENT.get(path.suffix.lower())
            relative = path.relative_to(root)
            if not marker or not path.is_file() or set(relative.parts) & _NOT_SOURCE or path.stat().st_size > 400_000:
                continue
            if contract.owned_by_the_harness(root, relative.as_posix()):
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            lines = text.splitlines(keepends=True)
            comments = (_python_comment_lines(text) if path.suffix.lower() == ".py"
                        else {i for i, line in enumerate(lines) if line.lstrip().startswith(marker)})
            if not comments:
                continue
            drop: set[int] = set()
            i = 0
            while i < len(lines):
                if i not in comments:
                    i += 1
                    continue
                indent = len(lines[i]) - len(lines[i].lstrip())
                j = i
                while j + 1 < len(lines) and j + 1 in comments and len(lines[j + 1]) - len(lines[j + 1].lstrip()) == indent:
                    j += 1
                run = range(i, j + 1)
                if any(_THINKING_ALOUD.match(lines[k].lstrip()[len(marker):].strip()) for k in run):
                    drop |= {k for k in run if not _A_DIRECTIVE.match(lines[k].lstrip())}
                i = j + 1
            if drop:
                path.write_text("".join(line for k, line in enumerate(lines) if k not in drop), encoding="utf-8")
                changed.append(relative.as_posix())
    except Exception:  # noqa: BLE001 - a comment left in costs a handoff point, never the release
        logger.debug("Could not clean comments that think aloud", exc_info=True)
    return changed


#: A README's own section on its settings: a second one is never added.
_A_CONFIGURATION_HEADING = re.compile(r"^#{1,6}[ \t]+(?:configuration|configuring|environment(?: variables)?|settings)\b",
                                      re.I | re.M)
#: The longest cell the README's tables are given; a longer one is cut at a sentence's end, never inside a word.
MOST_CELL_CHARACTERS = 120
#: A default is a value, not a sentence: one longer than this many words is no default the table can show.
MOST_DEFAULT_WORDS = 4
#: A meaning shorter than this many words says nothing a reader can use ("required, no").
FEWEST_MEANING_WORDS = 3


def _a_clean_cell(text: str, most: int = MOST_CELL_CHARACTERS) -> str:
    """A table cell as a reader can read it, or "" when it cannot be made whole (LF.2154).

    Measured on five of fifteen releases: cells were cut at a fixed count mid-word ("uvicorn exi"), began with the
    ", " or ". " a removed word left, or spoke of the run's own machinery ("per the harness script"). The text is
    trimmed of the punctuation a removed word leaves, a longer one is cut at its last sentence's end within `most`,
    and one that still cannot be whole - no sentence's end to cut at, a backtick or bracket left open, the run's own
    machinery named - is given up.
    """
    said = " ".join(str(text or "").replace("|", "/").split()).strip(" ,.;:-\u2013\u2014")
    if not said or re.search(r"\bharness", said, re.I):
        return ""
    if len(said) > most:
        cut = said[:most]
        end = cut.rfind(". ")
        said = cut[:end] if end > 0 else ""
    if said.count("`") % 2 or said.count("(") != said.count(")") or said.count("[") != said.count("]"):
        return ""
    return said


def _a_clean_row(name: str, default: str, meaning: str) -> tuple[str, str, str] | None:
    """A Configuration row whose every cell is whole, or None when its meaning is not (the row is left out)."""
    value = _a_clean_cell(default, 60)
    if len(value.split()) > MOST_DEFAULT_WORDS:
        value = ""
    said = _a_clean_cell(meaning)
    if said == "read by `start.sh`" or len(said.split()) >= FEWEST_MEANING_WORDS:
        return name, value, said
    return None


#: A status a route answers when it serves what it is for: the table lists these, never a probe of a refusal.
_SERVES = range(200, 400)


def _the_route_rows(locked: list, root: Path) -> list[str]:
    """One row per route the product serves, with what it does in its criterion's own words (LF.2154).

    Measured on two releases: the table listed every contract line - method, path and status alone, a route once per
    status, and the probes' own paths (`/notes/999999`, `/unknown`) as routes. A line whose status is a refusal is a
    probe, not a route; a route is named once; what it does is its criterion's text, whole, or its status when that
    cannot be read whole.
    """
    from app.acceptance import suite

    try:
        said = {c.id: c.text for c in suite.criteria(root)}
    except Exception:  # noqa: BLE001 - the status stands in
        said = {}
    rows: dict[tuple[str, str], str] = {}
    for check in locked:
        if check.status and check.status not in _SERVES:
            continue
        key = (check.method, _shape(check.path))
        if key in rows:
            continue
        meaning = _a_clean_cell(said.get(check.criterion, ""))
        rows[key] = (f"| {check.method} | `{check.path}` | "
                     + (meaning or (f"answers {check.status}" if check.status else "")) + " |")
    return list(rows.values())


def complete_the_handoff(repo_root: str | Path) -> list[str]:
    """Write what the harness itself knows into the README - how to run the product, the routes it serves; the files written.

    A model was sent back from the release for a README while every fact it
    needs is the harness's own: the pack's commands and the routes locked in
    the interface contract. Measured on a Measure run that passed every hidden
    test: the product had no README, so with this check on every release
    would have gone back to the lead for one. Written from those facts, it
    costs no model call; what it cannot know is still asked for. Off with
    the switch (comments that think aloud are removed first, always); never raises. With no pack the facts are the project's own
    start command and the suite's declared one, measured on a run that spent two
    rounds of the sprint on a one-line README; with none of them known, no README
    is begun and the lack stays. Appends, after the README's shape is put right (`repair_the_readme`, always on): a
    README that lost its top, or holds empty sections, was handed over as it was (LF.2103). Before the README is read,
    the project's own `start.sh` is given the defaults the packs' start files have (`default_what_the_start_reads`,
    always on, LF.2128), so its Configuration table names them; a service with no `start.sh` is given one first
    (`give_a_service_its_start_file`, always on, LF.2255).
    """
    remove_thinking_aloud(repo_root)
    give_a_service_its_start_file(repo_root)
    default_what_the_start_reads(repo_root)
    repaired = repair_the_readme(repo_root)
    if not enabled():
        return repaired
    try:
        from app.acceptance.interface_contract import the_locked_contract
        from app.stacks import contract

        root = Path(repo_root)
        found = contract.the_pack(root)
        pack, record = found if found else (None, contract.read(root) or {})
        project = str((record or {}).get("project") or "") or _the_pinned_project(root)
        if pack is None:
            install, start, test = _what_a_project_with_no_pack_declares(root)
            if not (install or start or test) and _the_readme(root, project) is None:
                return repaired
        readme = _the_readme(root, project) or (root / project / "README.md" if project else root / "README.md")
        text = readme.read_text(encoding="utf-8", errors="replace") if readme.is_file() else (
            f"# {(record or {}).get('title') or project or root.name}\n")
        added = ""
        ways = _ways_to_run(root, project, pack)
        shown = _the_commands_shown(text)
        if not any(way in shown for way in ways):
            base = root / project if project else root
            if pack is None:
                commands = [*install, *start, *test]
            else:
                commands = [shlex.join(argv) for argv in getattr(pack, "install", ()) or ()]
                # A library has nothing to start: a start file in one is no way to use it (LF.2154).
                commands += [] if getattr(pack, "kind", "") == "library" else (
                    ["sh start.sh"] if (base / "start.sh").is_file() else _the_pack_s_start(pack, base))
                commands += [shlex.join(getattr(pack, name, ()) or ()) for name in ("unit_test", "acceptance_test")]
            # A command the README already has is not added again, on a later attempt included.
            commands = [c for c in dict.fromkeys(commands) if c.strip() and c not in shown]
            if commands:
                # A README at the workspace root runs the project's commands from the project.
                where = (f"From `{project}/`:" if project and readme.parent != root / project else "From this directory:")
                added += _the_running_and_testing_sections(where, commands, install if pack is None else [
                    shlex.join(argv) for argv in getattr(pack, "install", ()) or ()],
                    test if pack is None else [shlex.join(getattr(pack, name, ()) or ()) for name in ("unit_test", "acceptance_test")])
        # The specification's variables, else the ones the start script reads with their defaults (HR2.G.4).
        started = _what_the_start_script_reads(root / project if project else root)
        # A variable the specification gives no default takes the one the start script gives it (LF.2062): measured on
        # one release, the README said `DATA_DIR` had none, and that the service refuses to start without it.
        given = {name: default for name, default, _ in started}
        specified = _the_configuration(root)
        # Only a name the product's code or start script reads (LF.2104): measured on four releases, a specification's
        # sentences about what it does not read gave rows named `TOML`, `CFG` and `URL`.
        read = _what_the_product_reads(root / project if project else root, [name for name, _, _ in specified])
        declared = [(name, default or given.get(name, ""), meaning)
                    for name, default, meaning in specified if read is None or name in read or name in given] or started
        variables = [row for row in (_a_clean_row(*v) for v in declared if v[0] not in text) if row]
        if not variables:
            # Every description unreadable: the names still go, each with the start script's default. Measured on one
            # release, long sentences for `PORT`, `DATA_DIR` and `HOST` left a README naming no setting at all.
            variables = [(name, given.get(name, ""), "a setting the product reads")
                         for name, _, _ in declared if name not in text]
        if variables and not _A_CONFIGURATION_HEADING.search(text):
            # What the product reads, from the specification's own Configuration (HR2.PR.2): 3 of 63 READMEs named
            # `PORT` or `DATA_DIR`, though every specification listed them. A README with a section of its own on its
            # settings is not given a second (LF.2154).
            added += ("\n## Configuration\n\n| Variable | Default | What it sets |\n| --- | --- | --- |\n"
                      + "\n".join(f"| `{name}` | {default} | {meaning} |" for name, default, meaning in variables) + "\n")
        added += _the_using_section(text + added, the_locked_contract(root), root, root / project if project else root)
        locked = [c for c in the_locked_contract(root) if c.kind == "http"]
        # Named in the README itself: the specification under `docs/` naming the routes once kept the table out of
        # the README a stranger reads (HR2.PR.2: 3 of 63 READMEs named a route).
        missing = set(_routes_not_named(text + "\n" + added, list(
            dict.fromkeys((c.method, c.path) for c in locked))))
        rows = _the_route_rows([c for c in locked if f"{c.method} {c.path}" in missing], root)
        if rows:
            added += ("\n## What it serves\n\n| Method | Path | What it does |\n| --- | --- | --- |\n"
                      + "\n".join(rows) + "\n")
        if not added:
            return repaired
        readme.parent.mkdir(parents=True, exist_ok=True)
        readme.write_text(text.rstrip("\n") + "\n" + added, encoding="utf-8")
        return list(dict.fromkeys([*repaired, readme.relative_to(root).as_posix()]))
    except Exception:  # noqa: BLE001 - what is left is asked for, as before
        logger.warning("Could not complete the product's README", exc_info=True)
        return repaired


#: The README section that names what the release does not deliver.
SCOPE_CUTS_HEADING = "## Scope cuts"
#: The README section an earlier release wrote on the criteria built whose locked test was judged faulty: removed on a
#: later release, never written (LF.2154).
FAULTY_TESTS_HEADING = "## Faulty tests"
_A_SECTION = re.compile(rf"^(?:{re.escape(SCOPE_CUTS_HEADING)}|{re.escape(FAULTY_TESTS_HEADING)})\n.*?(?=^## |\Z)",
                        re.M | re.S)


def name_the_scope_cuts(repo_root: str | Path, cuts: dict[str, str]) -> list[str]:
    """Name in the README each criterion the release ships unproven, one plain line each (LR.42); the files written.

    The release notes and the evidence page named them; the README a stranger reads did not, so a product shipped
    without a criterion read as the whole brief delivered. Rewrites its own section on a later release, and removes it
    when nothing is cut. A quality fix, always on; never raises.

    One line per criterion, its text whole and no more (LF.2154): measured on two releases, the section carried the
    run's own dispute text cut mid-word, the same deferral sentence fourteen times, and a "Faulty tests" section about
    locked tests. Why a criterion was cut, and a criterion built whose locked test was judged faulty, are the delivery
    notes' to say; a criterion built is no cut, so the README says nothing of it.
    """
    try:
        from app.acceptance import suite
        from app.stacks import contract

        root = Path(repo_root)
        found = contract.the_pack(root)
        _, record = found if found else (None, contract.read(root) or {})
        record = record or {}
        project = str(record.get("project") or "") or _the_pinned_project(root)
        readme = _the_readme(root, project)
        if readme is None and not cuts:
            return []
        readme = readme or (root / project / "README.md" if project else root / "README.md")
        text = readme.read_text(encoding="utf-8", errors="replace") if readme.is_file() else (
            f"# {record.get('title') or project or root.name}\n")
        kept = _A_SECTION.sub("", text).rstrip("\n") + "\n"
        said = {c.id: " ".join(c.text.split()) for c in suite.criteria(root)} if cuts else {}
        ordered = sorted(cuts.items(), key=lambda item: (re.sub(r"\d+", "", item[0]),
                                                        int(re.sub(r"\D", "", item[0]) or 0)))
        # A criterion deferred because its locked test fails whatever is built is built (LF.2104).
        lines = [f"- **{cid}**" + (f": {said[cid]}" if said.get(cid) else "")
                 for cid, why in ordered if not str(why).startswith(suite.JUDGED_A_FAULTY_TEST)]
        if lines:
            kept += ("\n" + SCOPE_CUTS_HEADING + "\n\nThis release does not deliver these acceptance criteria of the "
                     "brief; nothing proves them, so do not rely on them:\n\n" + "\n".join(dict.fromkeys(lines)) + "\n")
        if kept == text:
            return []
        readme.parent.mkdir(parents=True, exist_ok=True)
        readme.write_text(kept, encoding="utf-8")
        return [readme.relative_to(root).as_posix()]
    except Exception:  # noqa: BLE001 - the release notes still name them
        logger.warning("Could not name the scope cuts in the README", exc_info=True)
        return []


__all__ = ["FAULTY_TESTS_HEADING", "ON_BY_DEFAULT", "README_NAMES", "SCOPE_CUTS_HEADING", "START_DEFAULTS_ADDED",
           "START_FILE_WRITTEN", "START_IS_NOT_A_SHELL_SCRIPT", "complete_the_handoff", "default_what_the_start_reads",
           "enabled", "give_a_service_its_start_file", "name_the_scope_cuts", "repair_the_readme", "structure_problems",
           "what_the_handoff_lacks",
           "what_the_start_was_given"]


declare_switch("RELEASE_DOCS_REQUIRED", "PREMIUM_DEEP_VERIFICATION", review_by="2027-01-15")
