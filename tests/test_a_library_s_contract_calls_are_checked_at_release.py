"""A library's contract lines are calls of its public interface, read as such and made at release (OR.4).

Measured on two library runs: ten and five contract lines were written as calls - `AC-2 textkit.word_count("a b\\nc")
-> 3`, `AC-3 import textkit; textkit.truncate('hello', 2) raises ValueError` - followed none of the contract's three
forms and went unchecked at release. A fourth form reads them; at release each call is made the way a caller makes it,
by a script in the library's language through the sandbox's testing role.

Here the library is a small real package; only the sandbox's container is replaced, by a runner that asks the
sandbox's own rule what the testing role may run and then runs it locally.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import textwrap

import pytest

from app.acceptance import contract_calls, interface_contract as ic
from app.acceptance import suite
from app.stacks import contract, pack_named
from app.tools import sandbox

#: As the two runs wrote them.
LINES = [
    "AC-5 import textkit -> success",
    'AC-1 textkit.slugify("Hello, World!") -> "hello-world"',
    'AC-2 textkit.word_count("a b\\nc") -> 3',
    "AC-3 import textkit; textkit.truncate('hello world', 8) -> 'hello...'",
    "AC-3 import textkit; textkit.truncate('hello', 2) raises ValueError",
    'AC-4 call textkit.title_case("hello world") -> "Hello World"',
]

LIBRARY = textwrap.dedent('''
    import re

    __version__ = "0.1.0"
    __all__ = ["slugify", "word_count", "truncate", "title_case"]


    def slugify(text):
        return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


    def word_count(text):
        return len(text.split())


    def truncate(text, limit, suffix="..."):
        if len(suffix) > limit:
            raise ValueError("the limit is shorter than the suffix")
        return text if len(text) <= limit else text[: limit - len(suffix)] + suffix


    def title_case(text):
        return TITLE(text)
''')


def _a_released_library(tmp_path, monkeypatch, title="str.title"):
    package = tmp_path / "textkit" / "textkit"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text(LIBRARY.replace("TITLE", title))
    contract.write(tmp_path, pack_named("python-library"), "textkit", "Text Kit", "textkit")
    state: dict = {}
    monkeypatch.setattr(suite, "_state", lambda root: state)
    monkeypatch.setattr(suite, "_save_state", lambda root, data: state.update(data))
    ic.record_at_lock(tmp_path, LINES)
    ran: list[list[str]] = []

    def runner(argv, category, working_directory):
        try:
            allowed = sandbox.validate_command(argv, "testing_specialist", tmp_path)
        except sandbox.CommandNotAllowed as refused:
            return {"error": str(refused)}
        ran.append(allowed)
        # The product's own environment is the container's; here the interpreter running the suite stands in for it.
        local = [sys.executable, *allowed[1:]] if os.path.basename(allowed[0]) in ("python", "python3") else allowed
        done = subprocess.run(local, cwd=tmp_path / working_directory, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=60)
        return {"returncode": done.returncode, "stdout": done.stdout, "stderr": done.stderr}

    return runner, ran


def _the_contract_gaps(gaps: list[str]) -> list[str]:
    return [g for g in gaps if "interface contract" in g]


def test_every_line_written_as_a_call_is_read_as_one():
    checks, unread = ic.parse(LINES)

    assert unread == []
    assert [c.kind for c in checks] == ["call"] * len(LINES)
    assert checks[0].imports == "import textkit" and checks[0].call == ""
    assert checks[4].imports == "import textkit" and checks[4].call == "textkit.truncate('hello', 2)"
    assert checks[4].raises == "ValueError" and checks[4].returns == ""
    assert checks[2].returns == "3" and checks[5].call == 'textkit.title_case("hello world")'


def test_a_library_that_keeps_its_calls_leaves_no_contract_gap(tmp_path, monkeypatch):
    runner, ran = _a_released_library(tmp_path, monkeypatch)

    gaps = ic.what_the_contract_checks_find(tmp_path, runner=runner)

    assert _the_contract_gaps(gaps) == []
    assert ran == [[".venv/bin/python", contract_calls.PYTHON_FILE]]
    assert not (tmp_path / "textkit" / contract_calls.PYTHON_FILE).exists()


def test_a_call_that_gives_another_result_is_a_broken_contract(tmp_path, monkeypatch):
    runner, _ = _a_released_library(tmp_path, monkeypatch, title="str.upper")

    gaps = _the_contract_gaps(ic.what_the_contract_checks_find(tmp_path, runner=runner))

    assert len(gaps) == 1, gaps
    assert "does not keep its interface contract" in gaps[0] and "[AC-4]" in gaps[0] and "'HELLO WORLD'" in gaps[0]


@pytest.mark.parametrize(("line", "why"), [
    ('AC-1 textkit.word_count("a") -> a count of the words', "described, not given"),
    ("AC-1 helper(2) -> 4", "does not export"),
    ("AC-1 textkit.word_count(a b) -> 2", "not Python"),
])
def test_a_call_nothing_can_settle_is_unchecked_never_broken(tmp_path, monkeypatch, line, why):
    runner, _ = _a_released_library(tmp_path, monkeypatch)
    checks, _ = ic.parse([line])

    failed, unchecked = contract_calls.kept(checks, tmp_path, "textkit", pack_named("python-library"),
                                            {"package": "textkit"}, runner)

    assert failed == [] and why in unchecked[0], unchecked


def test_a_call_line_on_a_stack_with_no_call_runner_is_said_unchecked(tmp_path):
    checks, _ = ic.parse(['AC-1 call textkit.word_count("a") -> 1'])

    failed, unchecked = contract_calls.kept(checks, tmp_path, "textkit", pack_named("python-cli"), {}, lambda *a: {})

    assert failed == [] and "no runner on this stack" in unchecked[0]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize("pack", ["node-library", "typescript-library"])
def test_a_node_library_s_calls_are_made_through_its_package_name(tmp_path, pack):
    ext = "ts" if pack.startswith("typescript") else "js"
    typed = ": string" if ext == "ts" else ""
    project = tmp_path / "strkit"
    (project / "src").mkdir(parents=True)
    (project / "package.json").write_text(f'{{"name": "strkit", "type": "module", "exports": "./src/index.{ext}"}}')
    (project / "src" / f"index.{ext}").write_text(
        f"export function words(text{typed}) {{ return text.split(/\\s+/).filter(Boolean); }}\n"
        f"export function shout(text{typed}) {{ if (!text) throw new RangeError('empty'); return text.toUpperCase(); }}\n")
    checks, unread = ic.parse([
        'AC-1 call words("a b\\nc") -> ["a", "b", "c"]', "AC-2 strkit.shout('') throws RangeError",
        'AC-3 call shout("hi") -> "hi"'])
    assert unread == []

    def runner(argv, category, working_directory):
        done = subprocess.run(argv, cwd=tmp_path / working_directory, capture_output=True, text=True, timeout=60)
        return {"returncode": done.returncode, "stdout": done.stdout, "stderr": done.stderr}

    failed, unchecked = contract_calls.kept(checks, tmp_path, "strkit", pack_named(pack), {"project": "strkit"}, runner)

    assert unchecked == [] and len(failed) == 1 and "[AC-3]" in failed[0] and "'HI'" in failed[0]
    assert not (project / contract_calls.NODE_FILE).exists()


def test_the_architect_is_told_the_call_form_in_words_free_of_the_product_words():
    import re

    from app.agents.principal_architect import TechnicalSpecificationOutput as TechnicalSpecification

    said = TechnicalSpecification.model_fields["interface_contract"].description
    assert "call ledger.total([1, 2]) -> 3" in said and "raises ValueError" in said
    assert not re.search(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", said, re.I)
