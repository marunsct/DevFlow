"""Capability tests for wordstats-cli (combined plan 2026-12-22, item 6), written from brief.md alone.

Each test holds one rule the brief states in one sentence that the hidden and quality sets do not check; it quotes
that sentence. Proven both ways by `scripts/bench/check_added_tests.py wordstats-cli` (`capability-breaks.json`).
The program is run as the hidden tests run it.
"""

import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

PRODUCT = os.environ["PRODUCT_DIR"]


def run(*args, stdin=None):
    env = {**os.environ, "PYTHONPATH": PRODUCT}
    return subprocess.run([sys.executable, "-m", "wordstats", *args], input=stdin, capture_output=True, text=True,
                          env=env, cwd=PRODUCT, timeout=60)


def _file(tmp_path: Path, text: str, name: str = "sample.txt") -> str:
    path = tmp_path / name
    path.write_bytes(text.encode("utf-8"))
    return str(path)


def _counts(stdout: str) -> list[str]:
    return stdout.split("\n")[:3]


def _expected(text: str) -> list[str]:
    """The brief's three counts for an ASCII text, worked out here: words are runs of letters, digits and
    apostrophes; every character counts; a last line without a newline still counts."""
    words = len(re.findall(r"[A-Za-z0-9']+", text))
    lines = text.count("\n") + (1 if text and not text.endswith("\n") else 0)
    return [f"words: {words}", f"lines: {lines}", f"characters: {len(text)}"]


def test_underscores_and_other_symbols_end_a_word(tmp_path):
    """A program that takes a word as a run of "word characters" (letters, digits and the underscore) counts
    snake_case as one word.

    Brief: "A word is a run of letters, digits and apostrophes."
    """
    text = "snake_case x2 3.14 rock'n'roll e-mail a+b=c #tag @me 2024\n"
    done = run(_file(tmp_path, text))
    assert done.returncode == 0, done.stderr
    assert _counts(done.stdout) == _expected(text) == ["words: 14", "lines: 1", f"characters: {len(text)}"]


def test_characters_are_counted_not_bytes(tmp_path):
    """Letters outside ASCII take more than one byte each in the file; each is one character.

    Brief: "`characters` counts every character, newlines included."
    """
    text = "café naïve\n日本語のテキスト\n"
    done = run(_file(tmp_path, text))
    assert done.returncode == 0, done.stderr
    assert f"characters: {len(text)}" in _counts(done.stdout), done.stdout


def test_blank_lines_are_lines(tmp_path):
    """Every line counts, an empty one and one of spaces as much as one with words in it.

    Brief: "`lines` is the number of lines; a last line without a newline still counts."
    """
    for text in ("a\n\nb\n", "\n", "\n\n\n", "a\n\n  \nb", "  \n", "x\n\n"):
        done = run(_file(tmp_path, text))
        assert done.returncode == 0, done.stderr
        assert _counts(done.stdout) == _expected(text), (text, done.stdout)


def test_json_matches_the_plain_output_for_any_text(tmp_path):
    """The hidden tests compare the JSON with fixed numbers on one text; here the two outputs are compared with each
    other, the counts and the top words, on several texts.

    Brief: "JSON output parses and matches the plain output"
    """
    texts = ("", "one\ntwo", "Dog dog DOG cat\n\nbird's bird's\n", "a b c d e f g a b c a b a\n",
             "it's It's ITS its\r\n2024 2024 x\n")
    for n, text in enumerate(texts):
        path = _file(tmp_path, text, f"t{n}.txt")
        plain, as_json = run(path), run(path, "--json")
        assert plain.returncode == 0 and as_json.returncode == 0, (plain.stderr, as_json.stderr)
        counts = dict(line.split(": ") for line in _counts(plain.stdout))
        assert json.loads(as_json.stdout) == {key: int(value) for key, value in counts.items()}, text
        top_plain, top_json = run(path, "--top", "3"), run(path, "--top", "3", "--json")
        rows = [line.rsplit(" ", 1) for line in top_plain.stdout.strip().splitlines()]
        assert json.loads(top_json.stdout) == {"top": [{"word": w, "count": int(c)} for w, c in rows]}, text


def test_standard_input_is_counted_like_a_file(tmp_path):
    """The hidden test reads a word count from standard input; here every count and the top words.

    Brief: "Read standard input when the file is given as `-`"
    """
    text = "Ab ab\n\nc ab'\nlast line"
    from_file = run(_file(tmp_path, text))
    from_stdin = run("-", stdin=text)
    assert from_stdin.returncode == 0, from_stdin.stderr
    assert _counts(from_stdin.stdout) == _counts(from_file.stdout) == _expected(text)
    top = run("-", "--top", "2", stdin=text)
    words = Counter(w.lower() for w in re.findall(r"[A-Za-z0-9']+", text))
    expected = sorted(words.items(), key=lambda item: (-item[1], item[0]))[:2]
    assert top.stdout.strip().splitlines() == [f"{w} {c}" for w, c in expected]


def test_a_missing_file_is_an_error_with_json_or_top_as_well(tmp_path):
    """Asked for JSON or for the top words, a missing file is still an error: nothing on standard output (no JSON
    error object, no empty list) and status 2.

    Brief: "A file that does not exist prints an error to standard error and exits with status 2."
    """
    missing = str(tmp_path / "nope.txt")
    for args in (("--json", missing), (missing, "--top", "3"), (missing, "--top", "3", "--json")):
        done = run(*args)
        assert done.returncode == 2, (args, done.returncode)
        assert done.stderr.strip() and not done.stdout.strip(), (args, done.stdout)
