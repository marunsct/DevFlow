"""Hidden tests for the change: unique words, a minimum length for the top list, a checked top (brief.md's Interface)."""

import json
import os
import subprocess
import sys
from pathlib import Path

PRODUCT = os.environ["PRODUCT_DIR"]
TEXT = "The cat and the hat.\nTHE CAT sat on a mat, it's it's\n"  # different words: the cat and hat sat on a mat it's


def run(*args, stdin=None):
    env = {**os.environ, "PYTHONPATH": PRODUCT}
    return subprocess.run([sys.executable, "-m", "wordstats", *args], input=stdin, capture_output=True, text=True,
                          env=env, cwd=PRODUCT, timeout=60)


def _file(tmp_path: Path, text=TEXT) -> str:
    path = tmp_path / "sample.txt"
    path.write_text(text)
    return str(path)


def test_unique_counts_the_different_words_in_lower_case(tmp_path):
    done = run(_file(tmp_path), "--unique")
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip().splitlines() == ["unique: 9"]


def test_unique_as_json(tmp_path):
    done = run(_file(tmp_path), "--unique", "--json")
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == {"unique": 9}


def test_min_length_leaves_short_words_out_of_the_top(tmp_path):
    done = run(_file(tmp_path), "--top", "3", "--min-length", "4")
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip().splitlines() == ["it's 2"]
    done = run(_file(tmp_path), "--top", "2", "--min-length", "3")
    assert done.stdout.strip().splitlines() == ["the 3", "cat 2"]


def test_min_length_with_json_top(tmp_path):
    done = run(_file(tmp_path, "aa b aa ccc b b dddd"), "--top", "2", "--min-length", "2", "--json")
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == {"top": [{"word": "aa", "count": 2}, {"word": "ccc", "count": 1}]}


def test_a_top_below_one_is_an_error(tmp_path):
    for n in ("0", "-3"):
        done = run(_file(tmp_path), "--top", n)
        assert done.returncode == 2, (n, done.returncode)
        assert done.stderr.strip() and not done.stdout.strip(), n
