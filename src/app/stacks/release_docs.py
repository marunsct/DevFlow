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

import json
import logging
import re
import shlex
from pathlib import Path
from typing import Any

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


def _the_using_section(text: str, locked: list, root: Path | None = None) -> str:
    """For a product used by command or call (a command-line tool, a library): its contract's own commands, as
    examples; "" otherwise.

    A tool has no start script, so the README said how to install and test it and never how to use it (measured on
    the first release with LF.715). Its locked contract holds exactly that, one line per command. A library's calls
    are not locked as commands, so its README said nothing of how to call it (measured on one release): those come
    from the specification's own Interface Contract.
    """
    calls = [_a_call_as_an_example(c) for c in locked if c.kind == "call"]
    commands = ([c.command for c in locked if c.kind == "command" and c.command] + calls
                or _the_specified_commands(root))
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
_ANY_NAMED_SETTING = re.compile(r"(?<![\w`])`?([A-Z][A-Z0-9]*_[A-Z0-9_]+|[A-Z]{3,}[A-Z0-9]*)`?(?![\w])")
_CALLED_A_SETTING = re.compile(r"\b(?:environment(?:\s+variable)?|env(?:\s+var(?:iable)?)?|variable|setting)\b", re.I)
_ITS_DEFAULT = re.compile(r"\bDefault(?:s to)?:?\s*(.+?)(?:\.\s|\.?$)", re.IGNORECASE)


def _the_configuration(root: Path) -> list[tuple[str, str, str]]:
    """(name, default, what it sets) for each variable the specification's Configuration section lists."""
    try:
        text = (root / "docs" / "technical_specification.md").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    section = re.search(r"^## Configuration\s*$(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    found: list[tuple[str, str, str]] = []
    for line in (section.group(1) if section else "").splitlines():
        match = _A_VARIABLE.match(line)
        if not match:
            if not _A_NAMED_VARIABLE.match(line) and not _A_VARIABLE_IN_WORDS.match(line) \
                    and line.lstrip().startswith(("-", "*")) and _CALLED_A_SETTING.search(line):
                token = _ANY_NAMED_SETTING.search(line)
                if token and token.group(1) not in {name for name, _, _ in found}:
                    rest = line.lstrip(" -*").replace(token.group(0), "", 1).strip(" :-\u2013\u2014")
                    default = _ITS_DEFAULT.search(rest)
                    meaning = rest[:default.start()] if default else rest
                    meaning = re.sub(r"\(?\s*(?:environment\s+variable|env\s+var(?:iable)?)\s*\)?\s*[:.-]?", "", meaning, flags=re.I)
                    found.append((token.group(1),
                                  (default.group(1).strip(" '\"`") if default else "")[:60].replace("|", "/"),
                                  " ".join(meaning.split()).rstrip(" .:").replace("|", "/")[:160]))
                continue
            if named := _A_NAMED_VARIABLE.match(line):
                rest = named.group(2)
                default = _ITS_DEFAULT.search(rest)
                meaning = rest[:default.start()] if default else rest
                found.append((named.group(1), (default.group(1).strip(" '\"`") if default else "")[:60].replace("|", "/"),
                              " ".join(meaning.split()).rstrip(" .").replace("|", "/")[:160]))
                continue
            if words := _A_VARIABLE_IN_WORDS.match(line):
                rest = words.group(3)
                default = _ITS_DEFAULT.search(rest)
                meaning = rest[:default.start()] if default else rest
                default = default or _ITS_DEFAULT.search(words.group(2) or "")
                meaning = re.split(r"\s+Used by:", meaning)[0]
                found.append((words.group(1), (default.group(1).strip(" '\"`") if default else "")[:60].replace("|", "/"),
                              " ".join(meaning.split()).rstrip(" .").replace("|", "/")[:160]))
            continue
        fields = {}
        for part in match.group(2).split(";"):
            key, _, value = part.partition(":")
            fields[key.strip().lower()] = " ".join(value.split()).replace("|", "/")
        default = re.sub(r"\s*\(.*?\)", "", fields.get("default", ""))[:60]
        found.append((match.group(1), default, fields.get("description", "")[:160]))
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
    is begun and the lack stays. Only ever appends.
    """
    remove_thinking_aloud(repo_root)
    if not enabled():
        return []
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
                return []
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
                commands += ["sh start.sh"] if (base / "start.sh").is_file() else _the_pack_s_start(pack, base)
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
        declared = [(name, default or given.get(name, ""), meaning)
                    for name, default, meaning in _the_configuration(root)] or started
        variables = [v for v in declared if v[0] not in text]
        if variables:
            # What the product reads, from the specification's own Configuration (HR2.PR.2): 3 of 63 READMEs named
            # `PORT` or `DATA_DIR`, though every specification listed them.
            added += ("\n## Configuration\n\n| Variable | Default | What it sets |\n| --- | --- | --- |\n"
                      + "\n".join(f"| `{name}` | {default or ''} | {meaning} |" for name, default, meaning in variables) + "\n")
        added += _the_using_section(text + added, the_locked_contract(root), root)
        locked = [c for c in the_locked_contract(root) if c.kind == "http"]
        # Named in the README itself: the specification under `docs/` naming the routes once kept the table out of
        # the README a stranger reads (HR2.PR.2: 3 of 63 READMEs named a route).
        missing = set(_routes_not_named(text + "\n" + added, list(
            dict.fromkeys((c.method, c.path) for c in locked))))
        rows = [f"| {c.method} | `{c.path}` | {c.status or ''} |" for c in locked if f"{c.method} {c.path}" in missing]
        if rows:
            added += ("\n## What it serves\n\n| Method | Path | Answers |\n| --- | --- | --- |\n"
                      + "\n".join(dict.fromkeys(rows)) + "\n")
        if not added:
            return []
        readme.parent.mkdir(parents=True, exist_ok=True)
        readme.write_text(text.rstrip("\n") + "\n" + added, encoding="utf-8")
        return [readme.relative_to(root).as_posix()]
    except Exception:  # noqa: BLE001 - what is left is asked for, as before
        logger.warning("Could not complete the product's README", exc_info=True)
        return []


#: The README section that names what the release does not deliver.
SCOPE_CUTS_HEADING = "## Scope cuts"
_A_SECTION = re.compile(rf"^{re.escape(SCOPE_CUTS_HEADING)}\n.*?(?=^## |\Z)", re.M | re.S)


def name_the_scope_cuts(repo_root: str | Path, cuts: dict[str, str]) -> list[str]:
    """Name in the README each criterion the release ships unproven, with its text and why (LR.42); the files written.

    The release notes and the evidence page named them; the README a stranger reads did not, so a product shipped
    without a criterion read as the whole brief delivered. Rewrites its own section on a later release, and removes it
    when nothing is cut. A quality fix, always on; never raises.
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
        if cuts:
            said = {criterion.id: criterion.text for criterion in suite.criteria(root)}
            lines = [f"- **{cid}**" + (f" ({' '.join(said[cid].split())[:300]})" if said.get(cid) else "")
                     + f": {' '.join(str(why).split())[:400] or 'no reason recorded'}"
                     for cid, why in sorted(cuts.items(), key=lambda item: (re.sub(r"\d+", "", item[0]),
                                                                            int(re.sub(r"\D", "", item[0]) or 0)))]
            kept += ("\n" + SCOPE_CUTS_HEADING + "\n\nThis release does not deliver these acceptance criteria of the "
                     "brief; nothing proves them, so do not rely on them:\n\n" + "\n".join(lines) + "\n")
        if kept == text:
            return []
        readme.parent.mkdir(parents=True, exist_ok=True)
        readme.write_text(kept, encoding="utf-8")
        return [readme.relative_to(root).as_posix()]
    except Exception:  # noqa: BLE001 - the release notes still name them
        logger.warning("Could not name the scope cuts in the README", exc_info=True)
        return []


__all__ = ["ON_BY_DEFAULT", "README_NAMES", "SCOPE_CUTS_HEADING", "complete_the_handoff", "enabled",
           "name_the_scope_cuts", "what_the_handoff_lacks"]


declare_switch("RELEASE_DOCS_REQUIRED", "PREMIUM_DEEP_VERIFICATION")
