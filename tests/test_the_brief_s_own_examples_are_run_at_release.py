"""Examples written by a reader shown only the brief are run against the product at release (combined plan 2026-12-22,
item 5, behind `BRIEF_ONLY_EXAMPLES_AT_RELEASE`).

Measured (plateau review 2026-12-22, 4.2): about 15 of 22 real hidden losses were a rule of the brief changed in the
specification and then held by the locked suite - a slug that kept "rock-roll2024" joined against "each run of any other
characters turned into a single hyphen", a word rule that split at an apostrophe, a list answered wrapped in a key of
the specification's own. One model wrote the specification, the suite and the code from one reading, so the wrong
reading passed every internal check. On the first replay one example of fifteen held a right product to a wrong
result ("Hello, W..." for a ten-character limit), so a second, blind reading confirms each result.

The model endpoint and the sandbox are the edges stood in for; the runner's spec runs for real against a local server.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage

from app.acceptance import brief_examples as examples
from app.stacks import probe_modules

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

WORDS_BRIEF = """# Word counter

Run as `wc <file>` from the project folder. It prints `words: <n>`.
A word is a run of letters, digits and apostrophes.
A file that does not exist prints an error to standard error and exits with status 2.
"""

SLUG_BRIEF = """# Text toolkit

- `textkit.slugify(text)` returns the text's letters and digits in lower case, with each run of any other characters \
turned into a single hyphen and no hyphen at either end: `slugify("Hello, World!")` is `"hello-world"`.
- `textkit.truncate(text, limit, suffix="...")` returns the first `limit - len(suffix)` characters followed by \
`suffix`, exactly `limit` characters in all.
"""

POLLS_BRIEF = """# Polls

`POST /polls` with `{"question": "...", "options": ["...", "..."]}` creates one and answers 201 with the poll.
`GET /polls` lists every poll.
"""


def an_example(sentence: str, **form) -> dict:
    return {"sentence": sentence, "property": None, **form}


def a_reply(*items: dict) -> str:
    return json.dumps({"examples": list(items)})


def written(brief: str, *items: dict) -> list[examples.Example]:
    return examples.read(a_reply(*items), brief)


class SpyModel:
    """The model endpoint: answers each call in turn and keeps what it was sent."""

    def __init__(self, *replies: str):
        self.replies = list(replies)
        self.sent: list[list] = []

    def invoke(self, messages, **_):
        self.sent.append(messages)
        return AIMessage(content=self.replies.pop(0) if self.replies else "")


def a_workspace(root: Path, pack: str, project: str, files: dict[str, str]) -> Path:
    (root / ".harness").mkdir(parents=True)
    (root / ".harness" / "stack-pack.json").write_text(json.dumps({"pack": pack, "project": project,
                                                                   "package": project}))
    (root / ".project-directory").write_text(project)
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    return root


def a_local_runner(root: Path):
    """The sandbox: runs the command in the project folder, the project's interpreter being this one."""

    def run(argv, _category, project):
        argv = [sys.executable if part == ".venv/bin/python" else part for part in argv]
        done = subprocess.run(argv, cwd=root / project, capture_output=True, text=True, timeout=120,
                              env={"PYTHONPATH": str(root / project), "PATH": "/usr/bin:/bin"})
        return {"returncode": done.returncode, "stdout": done.stdout, "stderr": done.stderr}

    return run


APOSTROPHE_SPLITTING_COUNTER = '''import re, sys
try:
    text = open(sys.argv[1]).read()
except OSError:
    print("no such file", file=sys.stderr)
    sys.exit(2)
print(f"words: {len(re.findall(r'[A-Za-z0-9]+', text))}")
'''


# --- what the reader is asked and what is kept from its reply ---------------------------------------------------------

def test_the_reader_is_shown_the_brief_and_nothing_of_the_run(tmp_path, monkeypatch):
    monkeypatch.setenv("BRIEF_ONLY_EXAMPLES_AT_RELEASE", "on")
    root = a_workspace(tmp_path, "python-cli", "wc", {
        "docs/technical_specification.md": "A word is split at every apostrophe (specification's own rule).",
        "wc/wc/__main__.py": APOSTROPHE_SPLITTING_COUNTER,
    })
    example = an_example("A word is a run of letters, digits and apostrophes.",
                         command={"run": "wc notes.txt", "files": {"notes.txt": "don't stop"}, "prints": ["words: 2"]})
    model = SpyModel(a_reply(example), json.dumps({"results": {"1": {"prints": ["words: 2"]}}}))

    examples.at_release(root, lambda: model, brief=WORDS_BRIEF, runner=a_local_runner(root))

    sent = " ".join(str(message.content) for call in model.sent for message in call)
    assert len(model.sent) == 2
    assert "A word is a run of letters, digits and apostrophes." in str(model.sent[0][-1].content)
    assert "specification's own rule" not in sent
    assert "def " not in sent and "re.findall" not in sent


def test_an_example_quoting_words_the_brief_does_not_hold_is_dropped():
    found = written(WORDS_BRIEF,
                    an_example("A word is split at each apostrophe of the text.", command={"run": "wc a.txt",
                                                                                         "prints": ["words: 3"]}),
                    an_example("A word is a run of letters, digits and apostrophes.",
                               command={"run": "wc a.txt", "prints": ["words: 2"]}))

    assert [e.form["prints"] for e in found] == [["words: 2"]]


@pytest.mark.parametrize("item", [
    an_example("It prints `words: <n>`.", command={"run": "wc a.txt", "prints": ["words: 1"]},
               call={"call": "wc.count('a')", "returns": "1"}),
    an_example("It prints `words: <n>`.", command={"run": "wc a.txt"}),
    an_example("It prints `words: <n>`.", command={"run": "wc ../../etc/a.txt", "files": {"../../etc/a.txt": "x"},
                                                   "prints": ["words: 1"]}),
    an_example("`GET /polls` lists every poll.", http=[{"method": "FETCH", "path": "/polls", "status": 200}]),
], ids=["two forms", "no result", "a file outside the project", "no such method"])
def test_an_example_with_a_doubled_broken_or_unsafe_form_is_dropped(item):
    assert written(WORDS_BRIEF + POLLS_BRIEF, item) == []


def test_a_result_the_second_blind_reading_does_not_give_is_not_held_against_the_product():
    slug, wrong_sum = written(
        SLUG_BRIEF,
        an_example("each run of any other characters turned into a single hyphen",
                   call={"call": 'textkit.slugify("Rock & Roll 2024")', "returns": '"rock-roll-2024"'}),
        an_example("exactly `limit` characters in all",
                   call={"call": 'textkit.truncate("Hello, World!", 10)', "returns": '"Hello, W..."'}),
    )
    second_reading = json.dumps({"results": {"1": {"returns": "'rock-roll-2024'"}, "2": {"returns": '"Hello, ..."'}}})

    kept = examples.confirmed([slug, wrong_sum], second_reading)

    assert [e.form["call"] for e in kept] == ['textkit.slugify("Rock & Roll 2024")']


def test_the_second_reading_is_shown_each_input_without_its_result():
    item = written(WORDS_BRIEF, an_example("A word is a run of letters, digits and apostrophes.",
                                           command={"run": "wc a.txt", "files": {"a.txt": "don't"}, "exit": 0,
                                                    "prints": ["words: 1"]}))

    asked = examples.verify_request(WORDS_BRIEF, item)

    assert "don't" in asked and "wc a.txt" in asked
    assert "words: 1" not in asked


def test_what_the_readers_are_told_uses_none_of_the_banned_words():
    item = written(WORDS_BRIEF, an_example("It prints `words: <n>`.", command={"run": "wc a.txt",
                                                                             "prints": ["words: 1"]}))
    told = " ".join([examples.SYSTEM, examples.request("A brief."), examples.verify_request("A brief.", item)])

    assert BANNED.findall(told) == []


# --- holding the product to an example --------------------------------------------------------------------------------

@pytest.mark.parametrize("want, got, kept", [
    ([], {"polls": []}, False),
    ([], [{"id": 1}], True),
    ({"open": True}, {"id": 3, "question": "When?", "open": True}, True),
    ({"open": True}, {"open": 1}, False),
    ({"hours": 6.75}, {"hours": 6.8}, False),
    ({"hours": 2}, {"hours": 2.0}, True),
    ([{"option": "Sat"}, {"option": "Sun"}], [{"option": "Sun"}, {"option": "Sat"}], False),
    ([{"option": "Sat"}, {"option": "Sun"}], [{"option": "Sat"}, {"option": "Mon"}, {"option": "Sun"}], True),
], ids=["a list wrapped in a key", "a list with more items", "more fields", "true is not 1", "rounded",
        "a whole number as a decimal", "out of order", "in order with more between"])
def test_an_answer_holds_what_an_example_says_and_no_more(want, got, kept):
    assert examples.holds(want, got) is kept


@pytest.mark.parametrize("code, set_by_the_brief, differs", [
    (1, frozenset(), False),
    (1, frozenset({2}), True),
    (0, frozenset(), True),
], ids=["any failure where the brief sets no code", "the brief's own code", "a success"])
def test_a_failure_code_binds_only_where_the_brief_sets_it(code, set_by_the_brief, differs):
    form = {"run": "wc missing.txt", "exit": 2, "prints": [], "json": None}

    assert bool(examples.what_a_command_did(form, code, "", "no such file", set_by_the_brief)) is differs


# --- run against a product --------------------------------------------------------------------------------------------

def test_a_command_example_the_product_breaks_is_ruled_for_the_brief_and_names_the_locked_test(tmp_path, monkeypatch):
    monkeypatch.setenv("BRIEF_ONLY_EXAMPLES_AT_RELEASE", "on")
    root = a_workspace(tmp_path, "python-cli", "wc", {
        "wc/wc/__init__.py": "",
        "wc/wc/__main__.py": APOSTROPHE_SPLITTING_COUNTER,
        "wc/acceptance/test_words.py": "def test_words(run):\n    assert run(\"don't stop\") == 'words: 3'\n",
    })
    rule = an_example("A word is a run of letters, digits and apostrophes.",
                      command={"run": "wc notes.txt", "files": {"notes.txt": "don't stop"}, "exit": 0,
                               "prints": ["words: 2"]})
    missing = an_example("A file that does not exist prints an error to standard error and exits with status 2.",
                         command={"run": "wc nothing-here.txt", "exit": 2})
    model = SpyModel(a_reply(rule, missing),
                     json.dumps({"results": {"1": {"exit": 0, "prints": ["words: 2"]}, "2": {"exit": 2}}}))

    found = examples.at_release(root, lambda: model, brief=WORDS_BRIEF, runner=a_local_runner(root))

    assert len(found) == 1
    assert found[0].startswith(examples.SAID)
    assert '"A word is a run of letters, digits and apostrophes."' in found[0]
    assert "words: 3" in found[0]
    assert "acceptance/test_words.py:2" in found[0]
    assert not (root / "wc" / examples.FILES_DIR).exists()


class _WrappedPolls(BaseHTTPRequestHandler):
    """A service that answers the list wrapped in a key of its own, as one specification wrote it."""

    def _answer(self, status: int, body) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):  # noqa: N802 - the handler's own name
        self.rfile.read(int(self.headers.get("content-length") or 0))
        self._answer(201, {"id": 7, "question": "When?", "options": ["Sat", "Sun"], "open": True})

    def do_GET(self):  # noqa: N802
        self._answer(200, {"polls": [{"id": 7, "question": "When?"}]})

    def log_message(self, *_):
        pass


@pytest.fixture
def a_wrapping_service():
    server = HTTPServer(("127.0.0.1", 0), _WrappedPolls)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


def test_a_request_example_runs_through_the_pack_s_own_runner_and_finds_a_list_wrapped_in_a_key(
        tmp_path, a_wrapping_service):
    root = a_workspace(tmp_path, "python-http-api", "polls", {
        "polls/acceptance/conftest.py": ("import pytest\n\n\n@pytest.fixture\ndef base_url():\n"
                                         f"    return {a_wrapping_service!r}\n"),
    })
    created = an_example("`POST /polls` with `{\"question\": \"...\", \"options\": [\"...\", \"...\"]}` creates one "
                         "and answers 201 with the poll.",
                         http=[{"method": "POST", "path": "/polls", "body": {"question": "When?",
                                                                            "options": ["Sat", "Sun"]},
                                "status": 201, "json": {"question": "When?"}}])
    listed = an_example("`GET /polls` lists every poll.",
                        http=[{"method": "POST", "path": "/polls", "body": {"question": "When?",
                                                                           "options": ["Sat", "Sun"]}},
                              {"method": "GET", "path": "/polls", "status": 200, "json": [{"question": "When?"}]}])

    outcomes = examples.run(root, written(POLLS_BRIEF, created, listed), runner=a_local_runner(root))

    assert [o.verdict for o in outcomes] == ["agrees", "disagrees"]
    assert '"polls"' in outcomes[1].said
    assert not (root / "polls" / "acceptance" / probe_modules.BRIEF_EXAMPLES_FILES["pytest"]).exists()


# --- the switch and what is kept --------------------------------------------------------------------------------------

def test_with_the_switch_off_nothing_is_asked_or_run(tmp_path, monkeypatch):
    monkeypatch.setenv("BRIEF_ONLY_EXAMPLES_AT_RELEASE", "off")
    model = SpyModel(a_reply(an_example("It prints `words: <n>`.", command={"run": "wc a.txt",
                                                                          "prints": ["words: 1"]})))
    ran: list = []

    found = examples.at_release(tmp_path, lambda: model, brief=WORDS_BRIEF, runner=lambda *a: ran.append(a))

    assert found == [] and model.sent == [] and ran == []


def test_the_examples_are_kept_by_their_brief_and_not_asked_for_again(tmp_path):
    asked: list[str] = []
    item = written(WORDS_BRIEF, an_example("It prints `words: <n>`.", command={"run": "wc a.txt",
                                                                             "prints": ["words: 1"]}))

    def author(brief):
        asked.append(brief)
        return item

    first = examples.kept_or_written(tmp_path, WORDS_BRIEF, author)
    again = examples.kept_or_written(tmp_path, WORDS_BRIEF, author)
    other = examples.kept_or_written(tmp_path, WORDS_BRIEF + "\nAnother rule.", author)

    assert first == again == other == item
    assert len(asked) == 2


def test_a_disagreement_at_release_makes_the_product_not_deliverable(tmp_path, monkeypatch):
    from app import completion_verdict

    monkeypatch.setenv("BRIEF_ONLY_EXAMPLES_AT_RELEASE", "on")
    root = a_workspace(tmp_path, "python-cli", "wc", {"wc/wc/__init__.py": "",
                                                       "wc/wc/__main__.py": APOSTROPHE_SPLITTING_COUNTER})
    rule = an_example("A word is a run of letters, digits and apostrophes.",
                      command={"run": "wc notes.txt", "files": {"notes.txt": "don't stop"}, "prints": ["words: 2"]})
    model = SpyModel(a_reply(rule), json.dumps({"results": {"1": {"prints": ["words: 2"]}}}))

    found = examples.at_release(root, lambda: model, brief=WORDS_BRIEF, runner=a_local_runner(root))

    assert completion_verdict.verdict(found) == completion_verdict.NOT_DELIVERABLE


@pytest.mark.parametrize("item", [
    an_example("It prints `words: <n>`.", command={"run": "wc a.txt", "files": {"a.txt": "a b"}, "exit": 0,
                                                   "prints": ["words: 2"]}),
    an_example("`GET /polls` lists every poll.", http=[{"method": "GET", "path": "/polls", "status": 200,
                                                        "json": []}]),
    an_example("returns the text's letters and digits in lower case",
               call={"call": 'textkit.slugify("A b")', "returns": '"a-b"'}),
    an_example("It prints `words: <n>`.", page={"open": "/", "steps": [
        {"role": "textbox", "name": "Title", "fill": "Milk"}, {"role": "listitem", "name": "Add", "press": True},
        {"role": "switch", "name": "Done", "in": "Milk", "check": True}, {"reload": True}], "shows": ["Milk"]}),
], ids=["command", "requests", "call", "page"])
def test_an_example_kept_and_read_again_is_the_same_example(item):
    """Measured on the replay: a page example's pressing steps were written back without `press` and every one was
    dropped when the release read the kept examples again, so fourteen of fifteen were never run."""
    brief = WORDS_BRIEF + POLLS_BRIEF + SLUG_BRIEF
    first = written(brief, item)

    again = examples.from_dicts([e.as_dict() for e in first], brief)

    assert len(first) == 1 and again == first


@pytest.mark.parametrize("returns, again, kept", [
    ('"chapter-2-the-return"', "chapter-2-the-return", True),
    ("'A  B\\nC'", "A  B\nC", True),
    ("3", 3, True),
    ("3", "3", True),
    ("True", 1, False),
    ("[1, 2]", [1, 2], True),
    ('"Hello, W..."', "Hello, ...", False),
], ids=["a string as a JSON value", "an escaped newline", "a number", "a number as text", "true is not 1", "a list",
        "another string"])
def test_the_second_reading_confirms_a_result_written_as_a_value_or_a_literal(returns, again, kept):
    """Measured on the replay: the second reading answered strings as JSON values, and nine of fifteen results - the
    one that caught a lost slug among them - were dropped against the first reading's quoted literals."""
    first = written(SLUG_BRIEF, an_example("returns the text's letters and digits in lower case",
                                           call={"call": 'textkit.slugify("x")', "returns": returns}))

    assert bool(examples.confirmed(first, json.dumps({"results": {"1": {"returns": again}}}))) is kept


def test_the_whole_examples_of_a_reply_that_does_not_parse_are_kept():
    """Measured on the replay: one step written `{"checkbox", "name": "Done"}` broke the reply's JSON, and none of the
    whole examples around it was kept."""
    good = json.dumps(an_example("It prints `words: <n>`.", command={"run": "wc a.txt", "prints": ["words: 1"]}))
    broken = ('{"sentence": "It prints `words: <n>`.", "page": {"open": "/", "steps": [{"checkbox", "name": "Done"}],'
              ' "shows": ["x"]}}')
    reply = '{\n  "examples": [\n    ' + good + ",\n    " + broken + ",\n    " + good.replace("words: 1", "words: 2") \
        + "\n  ]\n}"

    found = examples.read(reply, WORDS_BRIEF)

    assert [e.form["prints"] for e in found] == [["words: 1"], ["words: 2"]]
