"""The README's worked examples, run and compared, before the milestone review reads the README.

Measured on a delivered command-line tool that passed every hidden test: its README showed wrong figures for the
brief's own sample, copied from the specification; a repair wrote another wrong figure; and no one had run the command
the README prints, though its input file was in the product. Here an example is run when nothing about it needs
guessing: one command of the product's own program, every file it names in the product, its output shown beside it.
What differs is told to the reviewer with both texts. No model call; at most `MOST_EXAMPLES` commands, and what they
write is put back.
"""
from __future__ import annotations

import logging
import re
import shlex
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Iterable, Sequence

logger = logging.getLogger(__name__)

MOST_EXAMPLES = 6
#: Characters of each text shown.
MOST_SHOWN = 600
TOLD = ("--- README examples the harness ran, that print something else ---\n"
        "Each command below was run as the README writes it. Where the README shows the wrong output, that is a major "
        "finding against the README, whose remediation is to copy what the command prints. Where the brief's own rule "
        "gives the README's output, the product is wrong instead: raise it against the product.")

_BLOCK = re.compile(r"^(?P<fence>`{3,}|~{3,})[ \t]*(?P<language>[\w+-]*)[^\n]*\n(?P<text>.*?)^(?P=fence)[ \t]*$", re.M | re.S)
_SHELL = frozenset({"sh", "bash", "shell", "console", "shell-session", "terminal", "zsh"})
_OUTPUT = frozenset({"", "text", "txt", "output", "console", "json", "csv", "plain", "plaintext"})
_MORE_THAN_A_COMMAND = re.compile(r"[|;&<>`]|\$[({A-Za-z_]|\\$")
#: An output shown in part, or with a value that stands for another.
_IN_PART = re.compile(r"\.\.\.|…|<[a-z][\w -]*>")
#: Words between a command and its output that say the output is not that command's as it is given.
_NOT_ITS_OUTPUT = re.compile(r"\n#{1,6} |\n\n.*\n\n", re.S)


@dataclass(frozen=True)
class Example:
    command: str
    shows: str


def examples(readme: str) -> list[Example]:
    """Each command of `readme` with the whole output it shows: a prompt's line and the lines under it, or a shell
    block of one command with an output block next to it."""
    found: list[Example] = []
    text = str(readme or "").replace("\r\n", "\n")
    blocks = list(_BLOCK.finditer(text))
    for index, block in enumerate(blocks):
        language, body = block["language"].lower(), block["text"]
        lines = [line for line in body.splitlines() if line.strip()]
        if language not in _SHELL or not lines:
            continue
        if any(line.startswith("$ ") for line in lines):
            command, shown = "", []
            for line in [*lines, "$ "]:
                if not line.startswith("$ "):
                    shown.append(line)
                    continue
                if command and shown:
                    found.append(Example(command, "\n".join(shown)))
                command, shown = line[2:].strip(), []
            continue
        commands = [line.strip() for line in lines if not line.lstrip().startswith("#")]
        following = blocks[index + 1] if index + 1 < len(blocks) else None
        if len(commands) == 1 and following is not None and following["language"].lower() in _OUTPUT \
                and following["text"].strip() \
                and not _NOT_ITS_OUTPUT.search("\n" + text[block.end():following.start()].strip() + "\n"):
            found.append(Example(commands[0], following["text"].strip("\n")))
    return [e for e in found if not _MORE_THAN_A_COMMAND.search(e.command) and not _IN_PART.search(e.shows)]


def as_the_product_runs_it(command: str, program: Sequence[str], names: Iterable[str]) -> list[str]:
    """`command` as the product's own program is run here; [] when it is another program's."""
    try:
        words = shlex.split(command)
    except ValueError:
        return []
    if not words or not program:
        return []
    if PurePosixPath(words[0]).name in set(names):
        return [*program, *words[1:]]
    # The program written out: the interpreter by whatever name, then the same words.
    rest = list(program[1:])
    interpreter = PurePosixPath(program[0]).name.rstrip("0123456789.")
    if rest and PurePosixPath(words[0]).name.rstrip("0123456789.") == interpreter and words[1:1 + len(rest)] == rest:
        return [*program, *words[1 + len(rest):]]
    return []


def _every_file_is_there(argv: Sequence[str], project: Path) -> bool:
    named = [word.rpartition("=")[2] for word in argv if re.search(r"/|\.[A-Za-z]\w{0,5}$", word.rpartition("=")[2])]
    return all((project / word).exists() for word in named)


def _plain(text: str) -> list[str]:
    return [" ".join(line.split()) for line in str(text or "").splitlines() if line.strip()]


def that_differ(readme: str, project: Path, program: Sequence[str], names: Iterable[str],
                run: Callable[[list[str]], dict[str, Any]]) -> list[str]:
    """What is told of each example whose command prints something else than the README shows."""
    told: list[str] = []
    ran = 0
    for example in examples(readme):
        argv = as_the_product_runs_it(example.command, program, names)
        if not argv or not _every_file_is_there(argv[len(program):], project) or ran >= MOST_EXAMPLES:
            continue
        ran += 1
        outcome = run(argv) or {}
        if outcome.get("error") or str(outcome.get("returncode")) != "0":
            continue  # not run, or refused: what it printed is no answer to compare
        printed = str(outcome.get("stdout") or "")
        both = _plain(f"{printed}\n{outcome.get('stderr') or ''}")
        if _plain(example.shows) in (_plain(printed), both) or not _plain(printed):
            continue
        told.append(f"- `{example.command[:200]}` prints:\n{printed.strip()[:MOST_SHOWN]}\n  The README shows:\n"
                    f"{example.shows.strip()[:MOST_SHOWN]}")
    return told


def told_to_the_review(repo_root: str | Path, runner: Any = None) -> str:
    """The section of the milestone review's request on the README's examples; "" when each holds or none can be run.
    Never raises."""
    try:
        from app.acceptance import suite
        from app.acceptance.interface_contract import (
            _put_back_what_the_commands_wrote, _the_product_s_program, _what_git_sees_changed,
        )
        from app.stacks.release_docs import README_NAMES
        from app.tools.untrusted_text import defanged

        root = Path(repo_root)
        project = (suite.location(root) or ("", ""))[0]
        readme = next((root / project / name for name in README_NAMES if (root / project / name).is_file()), None)
        program, names = _the_product_s_program(root)
        if readme is None or not program:
            return ""
        before = _what_git_sees_changed(root)
        run = runner or suite._sandbox_runner(root)  # noqa: SLF001 - the runner the contract's commands are run with
        try:
            told = that_differ(readme.read_text(encoding="utf-8", errors="replace"), root / project, program, names,
                               lambda argv: run(argv, "test", project))
        finally:
            _put_back_what_the_commands_wrote(root, before)
        return f"\n\n{TOLD}\n" + "\n".join(defanged(line, 2 * MOST_SHOWN + 300) for line in told) + "\n" if told else ""
    except Exception as error:  # noqa: BLE001 - the review reads the README as it did
        from app.observability.degraded import degraded

        degraded("readme_examples", error)
        return ""


__all__ = ["MOST_EXAMPLES", "TOLD", "Example", "as_the_product_runs_it", "examples", "that_differ",
           "told_to_the_review"]
