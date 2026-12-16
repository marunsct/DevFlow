"""Hidden acceptance tests for the accesslog-cli benchmark (held out, first contact), written from brief.md alone.

The brief names the command, `--top`, `--json` and the JSON's keys; `conftest.py` runs the program and reads them.
"""

import json
import re

from conftest import a_short_error, line, run, summary, top, write


def test_json_counts_the_requests_and_the_line_not_in_the_format(tmp_path):
    found = summary(tmp_path, [line("/", 200, 1000), line("/books", 200, 500), "this is not a log line",
                               line("/", 404, 200)])
    assert found["requests"] == 3 and found["skipped"] == 1, found


def test_json_counts_each_status_code_with_the_code_as_text(tmp_path):
    found = summary(tmp_path, [line("/", 200), line("/a", 200), line("/b", 404), line("/c", 500), line("/", 304)])
    assert found["statuses"] == {"200": 2, "404": 1, "500": 1, "304": 1}, found


def test_top_paths_come_most_requested_first(tmp_path):
    paths = ["/a", "/b", "/c", "/a", "/c", "/a"]
    found = summary(tmp_path, [line(p) for p in paths])
    assert top(found) == [("/a", 3), ("/c", 2), ("/b", 1)], found


def test_top_limits_the_paths_and_five_are_shown_without_it(tmp_path):
    paths = [f"/p{n}" for n in range(1, 8) for _ in range(8 - n)]
    lines = [line(p) for p in paths]
    assert top(summary(tmp_path, lines, "--top", "2")) == [("/p1", 7), ("/p2", 6)]
    assert top(summary(tmp_path, lines)) == [("/p1", 7), ("/p2", 6), ("/p3", 5), ("/p4", 4), ("/p5", 3)]


def test_a_path_is_counted_without_its_query_string(tmp_path):
    found = summary(tmp_path, [line("/books/dune?ref=mail"), line("/books/dune"), line("/home"),
                               line("/books/dune?page=2&sort=asc")])
    counts = dict(top(found))
    assert counts.get("/books/dune") == 3 and counts.get("/home") == 1, found
    assert not any("?" in path for path in counts), found


def test_bytes_are_totalled_and_a_dash_is_zero(tmp_path):
    found = summary(tmp_path, [line("/", 200, 100), line("/x", 304, "-"), line("/y", 200, 250)])
    assert found["bytes"] == 350, found


def test_lines_not_in_the_format_are_skipped_and_counted(tmp_path):
    cut_off = '203.0.113.7 - - [14/Dec/2026:09:15:02 +0000] "GET /cut HTTP/1.1"'
    found = summary(tmp_path, ["garbage from a crashed writer", line("/ok", 200, 10), cut_off, line("/ok", 404, 5)])
    assert found["requests"] == 2 and found["skipped"] == 2, found
    assert found["statuses"] == {"200": 1, "404": 1} and dict(top(found)) == {"/ok": 2}, found


def test_the_readable_summary_shows_the_requests_and_each_top_path_with_its_count(tmp_path):
    paths = ["/books", "/authors", "/books", "/cart", "/authors", "/books"]
    done = run(write(tmp_path, [line(p) for p in paths]), cwd=tmp_path)
    assert done.returncode == 0, (done.stderr + done.stdout)[-800:]
    try:
        parsed = json.loads(done.stdout)
    except ValueError:
        parsed = None
    assert not isinstance(parsed, (dict, list)), "the default summary is JSON, not one to read"
    lines = done.stdout.splitlines()
    for path, count in (("/books", 3), ("/authors", 2), ("/cart", 1)):
        holding = [text for text in lines if re.search(rf"(?<![\w/]){re.escape(path)}(?![\w/])", text)]
        assert any(re.search(rf"(?<![\d.]){count}(?![\d.])", text) for text in holding), (path, done.stdout)
    assert re.search(r"(?<![\d.])6(?![\d.])", done.stdout), done.stdout


def test_a_missing_file_is_a_short_error(tmp_path):
    done = run(str(tmp_path / "no-such.log"), cwd=tmp_path)
    assert a_short_error(done), (done.returncode, done.stderr[-500:], done.stdout[-300:])
