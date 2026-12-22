"""Hidden tests for the change: methods, bytes per top path and the status filter (brief.md's Interface)."""

import re

from conftest import a_short_error, line, run, summary, top, write


def test_json_counts_the_requests_of_each_method(tmp_path):
    rows = [line("/a"), line("/cart", method="POST"), line("/a"), line("/cart", method="POST"),
            line("/cart/1", method="DELETE"), "not a log line", line("/a", method="HEAD")]
    found = summary(tmp_path, rows)
    assert found["methods"] == {"GET": 2, "POST": 2, "DELETE": 1, "HEAD": 1}, found
    assert found["requests"] == 6 and found["skipped"] == 1, found
    assert summary(tmp_path, "")["methods"] == {}


def test_each_top_path_gives_the_bytes_served_for_it(tmp_path):
    rows = [line("/books", 200, 1000), line("/books?page=2", 200, 500), line("/cart", 404, "-"),
            line("/books", 304, "-"), line("/cart", 200, 70), line("/home", 200, 3)]
    found = summary(tmp_path, rows)
    assert found["top_paths"] == [{"path": "/books", "count": 3, "bytes": 1500},
                                  {"path": "/cart", "count": 2, "bytes": 70},
                                  {"path": "/home", "count": 1, "bytes": 3}], found
    assert found["bytes"] == 1573, found


def test_status_summarises_only_the_requests_with_that_code(tmp_path):
    rows = [line("/a", 200, 10), line("/gone", 404, 5), line("/b", 200, 20), line("/gone", 404, 7),
            line("/old", 404, "-", method="POST"), "garbage", line("/err", 500, 1)]
    found = summary(tmp_path, rows, "--status", "404")
    assert (found["requests"], found["skipped"], found["bytes"]) == (3, 1, 12), found
    assert found["statuses"] == {"404": 3} and found["methods"] == {"GET": 2, "POST": 1}, found
    assert top(found) == [("/gone", 2), ("/old", 1)], found
    none = summary(tmp_path, rows, "--status", "301")
    assert (none["requests"], none["skipped"], none["bytes"], none["statuses"], none["top_paths"]) == (
        0, 1, 0, {}, []), none


def test_status_works_with_top_and_the_readable_summary(tmp_path):
    rows = ([line("/x", 404)] * 3 + [line("/y", 404)] * 2 + [line("/z", 404)] + [line("/hot", 200)] * 9)
    assert top(summary(tmp_path, rows, "--status", "404", "--top", "2")) == [("/x", 3), ("/y", 2)]
    done = run(write(tmp_path, rows), "--status", "404", cwd=tmp_path)
    assert done.returncode == 0, (done.stderr + done.stdout)[-800:]
    assert "/hot" not in done.stdout, done.stdout
    for path, count in (("/x", 3), ("/y", 2), ("/z", 1)):
        holding = [text for text in done.stdout.splitlines()
                   if re.search(rf"(?<![\w/]){re.escape(path)}(?![\w/])", text)]
        assert any(re.search(rf"(?<![\d.]){count}(?![\d.])", text) for text in holding), (path, done.stdout)
    assert re.search(r"(?<![\d.])6(?![\d.])", done.stdout), done.stdout


def test_a_status_that_is_not_three_digits_is_a_short_error(tmp_path):
    log = write(tmp_path, [line("/a", 404), line("/b", 200)])
    assert run(log, "--status", "404", "--json", cwd=tmp_path).returncode == 0
    for value in ("4o4", "40", "4040", "abc"):
        done = run(log, "--status", value, cwd=tmp_path)
        assert a_short_error(done), (value, done.returncode, done.stderr[-300:])
