"""A library's contract call line the product fails, where the locked suite is silent, is judged against the brief once.

Measured on a library run: 8 of 8 hidden tests, 7 of 7 edge tests and the whole locked suite passed, and the release was
"not deliverable" on one line, `AC-6 call textkit.title_case("HELLO world\\tmixed CASE") -> "Hello World\\tmixed Case"`
- "it returned 'Hello World\\tMixed Case'". The brief says title case upper-cases the first letter of every word, a word
being a run of non-whitespace, so the product was right and the specification's made-up example wrong. The locked suite
made no such call (it asserted another input), so holding the line to the suite's own assertion could not reach it.
The model is the only thing stubbed; the package is a small real one, its calls made by a local runner.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import textwrap

import pytest
from langchain_core.messages import AIMessage

from app import completion_verdict
from app.acceptance import contract_example_judged, interface_contract as ic, suite
from app.stacks import contract, pack_named
from app.tools import sandbox

BRIEF = ("# Text Toolkit\n- `textkit.title_case(text)` upper-cases the first letter of every word and lower-cases the "
         "rest, leaving the whitespace exactly as it was. A word is a run of characters that are not whitespace.")
LINE = 'AC-6 call textkit.title_case("HELLO world\\tmixed CASE") -> "Hello World\\tmixed Case"'
LIBRARY = textwrap.dedent('''
    import re

    __all__ = ["title_case"]


    def title_case(text):
        return re.sub(r"\\S+", lambda m: m.group(0)[:1].upper() + m.group(0)[1:].lower(), text)
''')
#: The run's locked suite: title case asserted on other inputs, never on the line's.
SILENT_SUITE = textwrap.dedent('''
    import textkit


    def test_tabs_and_newlines_are_word_boundaries():
        assert (
            textkit.title_case("HELLO world\\tMIXED case\\nMORE")
            == "Hello World\\tMixed Case\\nMore"
        )


    def test_two_words():
        assert textkit.title_case("hello world") == "Hello World"
''')
#: A locked suite that asserts the line's own call, as the line does.
ASSERTING_SUITE = SILENT_SUITE + textwrap.dedent('''

    def test_the_line_s_call():
        assert textkit.title_case("HELLO world\\tmixed CASE") == "Hello World\\tmixed Case"
''')
GREEN = {"ran": True, "exit_code": 0, "passed": 3, "failed": 0}
RED = {"ran": True, "exit_code": 1, "passed": 2, "failed": 1}


class Model:
    """The judgement model at its edge: replies with `reply`, or raises it; records each request."""

    def __init__(self, reply):
        self.reply = reply
        self.requests: list[str] = []

    def invoke(self, messages, **_):
        self.requests.append("\n".join(str(m.content) for m in messages))
        if isinstance(self.reply, Exception):
            raise self.reply
        return AIMessage(content=self.reply)


def _verdict(follows: bool) -> str:
    return json.dumps({"product_follows_brief": follows, "reason": "the brief says a word is a run of non-whitespace"})


def _released(tmp_path, monkeypatch, *, locked=SILENT_SUITE, result=GREEN, switch="on"):
    monkeypatch.setenv("CONTRACT_EXAMPLE_JUDGED", switch)
    package = tmp_path / "textkit" / "textkit"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text(LIBRARY)
    (tmp_path / "textkit" / "acceptance").mkdir()
    (tmp_path / "textkit" / "acceptance" / "test_title_case.py").write_text(locked)
    contract.write(tmp_path, pack_named("python-library"), "textkit", "Text Kit", "textkit")
    state: dict = {}
    monkeypatch.setattr(suite, "_state", lambda root: state)
    monkeypatch.setattr(suite, "_save_state", lambda root, data: state.update(data))
    ic.record_at_lock(tmp_path, [LINE], brief=BRIEF)
    (tmp_path / suite.RESULT_FILE).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / suite.RESULT_FILE).write_text(json.dumps(result))

    def runner(argv, category, working_directory):
        allowed = sandbox.validate_command(argv, "testing_specialist", tmp_path)
        local = [sys.executable, *allowed[1:]] if os.path.basename(allowed[0]) in ("python", "python3") else allowed
        done = subprocess.run(local, cwd=tmp_path / working_directory, stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=60)
        return {"returncode": done.returncode, "stdout": done.stdout, "stderr": done.stderr}

    return runner


def _found(tmp_path, runner, model):
    return ic.what_the_contract_checks_find(tmp_path, runner=runner,
                                            judge=contract_example_judged.judge_with(lambda: model))


def _blocking(gaps):
    """The gaps held against the product: those that block, and the contract line not kept, a known defect (LF.2203)."""
    return [g for g in gaps if completion_verdict.is_blocking(g) or completion_verdict.is_a_known_defect(g)]


def test_a_product_the_brief_backs_against_the_example_is_delivered_with_a_note(tmp_path, monkeypatch):
    runner = _released(tmp_path, monkeypatch)
    model = Model(_verdict(True))

    gaps = _found(tmp_path, runner, model)

    assert _blocking(gaps) == [], gaps
    assert completion_verdict.verdict(gaps) == completion_verdict.DELIVERED
    assert len(gaps) == 1 and "title_case" in gaps[0] and "disagrees with the brief" in gaps[0]
    assert "a word is a run of non-whitespace" in gaps[0] and "'Hello World\\tMixed Case'" in gaps[0]


def test_the_model_is_asked_with_the_brief_the_example_and_what_the_product_gave(tmp_path, monkeypatch):
    runner = _released(tmp_path, monkeypatch)
    model = Model(_verdict(True))

    _found(tmp_path, runner, model)

    assert len(model.requests) == 1
    asked = model.requests[0]
    assert "A word is a run of characters that are not whitespace." in asked
    assert 'textkit.title_case("HELLO world\\tmixed CASE") -> "Hello World\\tmixed Case"' in asked
    assert "'Hello World\\tMixed Case'" in asked and "product_follows_brief" in asked


@pytest.mark.parametrize("reply", [_verdict(False), RuntimeError("the model timed out"), "I cannot tell."],
                         ids=["judged-against-the-product", "the-call-fails", "no-verdict"])
def test_without_a_clear_verdict_for_the_product_the_line_is_still_held_against_it(tmp_path, monkeypatch, reply):
    runner = _released(tmp_path, monkeypatch)

    gaps = _found(tmp_path, runner, Model(reply))

    assert len(_blocking(gaps)) == 1 and "it returned 'Hello World\\tMixed Case'" in _blocking(gaps)[0], gaps
    assert completion_verdict.verdict(gaps) == completion_verdict.DELIVERED_WITH_KNOWN_DEFECTS


@pytest.mark.parametrize("arranged", [
    {"locked": ASSERTING_SUITE},
    {"result": RED},
    {"switch": "off"},
], ids=["a-locked-test-asserts-the-call", "the-suite-is-not-green", "switch-off"])
def test_the_model_is_not_asked_and_the_line_is_held_against_the_product(tmp_path, monkeypatch, arranged):
    runner = _released(tmp_path, monkeypatch, **arranged)
    model = Model(_verdict(True))

    gaps = _found(tmp_path, runner, model)

    assert model.requests == []
    assert len(_blocking(gaps)) == 1 and "does not keep its interface contract" in _blocking(gaps)[0], gaps


def test_the_question_avoids_the_banned_words():
    asked = contract_example_judged.SYSTEM + contract_example_judged.request(BRIEF, "f(1)", "2", "3")

    assert not re.search(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", asked, re.I)
