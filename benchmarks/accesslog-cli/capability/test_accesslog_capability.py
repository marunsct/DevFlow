"""Capability tests for accesslog-cli (combined plan 2026-12-22, item 6), written from brief.md alone.

Each test holds one rule the brief states in one sentence that the hidden and quality sets do not check; it quotes
that sentence. Rankings and totals are computed here from the lines written (an independent oracle). Proven both ways
by `scripts/bench/check_added_tests.py accesslog-cli` (`capability-breaks.json`).
"""

import json
import random
import re

from conftest import line, run, summary, top, write


def _holding(text: str, needle: str) -> list[str]:
    return [row for row in text.splitlines() if re.search(rf"(?<![\w/.]){re.escape(needle)}(?![\w/.])", row)]


def _has_number(rows: list[str], number: int) -> bool:
    return any(re.search(rf"(?<![\d.]){number}(?![\d.])", row) for row in rows)


def test_the_top_paths_are_ranked_by_count_then_alphabet_at_every_cut(tmp_path):
    """Logs full of ties, cut at several sizes: the paths shown are exactly the first of the whole ranking.

    Brief: "The top paths come most requested first; paths asked for equally often go in alphabetical order."
    """
    rng = random.Random(20261222)
    names = ["/" + word for word in ("pear", "fig", "apple", "kiwi", "date", "lime", "plum", "cherry", "banana",
                                     "grape", "melon", "quince")]
    wrong = []
    for round_ in range(4):
        counts = {name: rng.choice((1, 2, 2, 3, 3, 4)) for name in names}
        paths = [name for name, count in counts.items() for _ in range(count)]
        rng.shuffle(paths)
        ranking = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
        log = write(tmp_path, [line(path) for path in paths], name=f"access-{round_}.log")
        for size in (1, 2, 3, 4, 6, 9, 12, 20):
            done = run(log, "--top", str(size), "--json", cwd=tmp_path)
            assert done.returncode == 0, (done.stderr + done.stdout)[-800:]
            shown = top(json.loads(done.stdout))
            if shown != ranking[:size]:
                wrong.append((round_, size, shown, ranking[:size]))
    assert wrong == []


def test_bytes_are_totalled_over_every_status(tmp_path):
    """The hidden set totals two 200 lines and a 304 with a dash; here every kind of status carries a size.

    Brief: "`bytes` is the total of the last field of every line, where a `-` means 0."
    """
    rng = random.Random(7)
    rows, total = [], 0
    for status in (200, 201, 204, 301, 302, 304, 400, 401, 403, 404, 418, 500, 502, 503) * 3:
        size = rng.choice(("-", rng.randint(0, 90000)))
        total += 0 if size == "-" else size
        rows.append(line(f"/s{status}", status, size))
    found = summary(tmp_path, rows)
    assert found["bytes"] == total and found["requests"] == len(rows), found


def test_requests_of_every_method_are_counted(tmp_path):
    """Every line the hidden set writes is a GET; the server logs other methods in the same format.

    Brief: "The server writes one line per request in the usual "common log format", like this:"
    """
    rows = [line("/cart", method="POST"), line("/cart", method="PUT"), line("/cart/7", method="DELETE"),
            line("/books", method="HEAD"), line("/books"), line("/cart", method="PATCH"), line("/", method="OPTIONS")]
    found = summary(tmp_path, rows)
    assert found["requests"] == 7 and found["skipped"] == 0, found
    assert dict(top(found)) == {"/cart": 3, "/books": 2, "/cart/7": 1, "/": 1}, found


def test_lines_with_any_host_user_zone_or_protocol_are_requests(tmp_path):
    """The hidden set's lines all come from one address with no user; the format names a host, an identity, a user.

    Brief: "The server writes one line per request in the usual "common log format", like this:"
    """
    rows = ['198.51.100.23 - frank [10/Oct/2026:13:55:36 -0700] "GET /a HTTP/1.0" 200 2326',
            'crawler.example.org - - [31/Dec/2026:23:59:59 +0900] "GET /a HTTP/2.0" 200 10',
            '2001:db8::1 ident alice [01/Jan/2026:00:00:00 +0000] "GET /b HTTP/1.1" 404 -',
            '10.0.0.5 - - [14/Dec/2026:09:15:02 +0530] "POST /b?x=1 HTTP/1.1" 500 7']
    found = summary(tmp_path, rows)
    assert (found["requests"], found["skipped"], found["bytes"]) == (4, 0, 2343), found
    assert found["statuses"] == {"200": 2, "404": 1, "500": 1}, found
    assert top(found) == [("/a", 2), ("/b", 2)], found


def test_a_line_whose_status_or_size_is_not_a_number_is_skipped_and_counts_for_nothing(tmp_path):
    """A parse that takes the last two words as status and size, unchecked, counts these.

    Brief: "A line that is not in the format above is not counted as a request, only in `skipped`."
    """
    rows = [line("/ok", 200, 10),
            '203.0.113.7 - - [14/Dec/2026:09:15:02 +0000] "GET /bad HTTP/1.1" OK 100',
            '203.0.113.7 - - [14/Dec/2026:09:15:02 +0000] "GET /bad HTTP/1.1" 200 12kb',
            '203.0.113.7 - - [14/Dec/2026:09:15:02 +0000] GET /bad HTTP/1.1 200 100',
            '203.0.113.7 - - 14/Dec/2026:09:15:02 +0000 "GET /bad HTTP/1.1" 200 100']
    found = summary(tmp_path, rows)
    assert (found["requests"], found["skipped"], found["bytes"]) == (1, 4, 10), found
    assert found["statuses"] == {"200": 1} and top(found) == [("/ok", 1)], found


def test_top_limits_the_paths_of_the_readable_summary_too(tmp_path):
    """The hidden set cuts the JSON only; the readable summary shows the same top paths.

    Brief: "`--top` and a number says how many top paths to show"
    """
    paths = ["/first"] * 4 + ["/second"] * 3 + ["/third"] * 2 + ["/fourth"]
    done = run(write(tmp_path, [line(p) for p in paths]), "--top", "2", cwd=tmp_path)
    assert done.returncode == 0, (done.stderr + done.stdout)[-800:]
    assert _has_number(_holding(done.stdout, "/first"), 4) and _has_number(_holding(done.stdout, "/second"), 3), \
        done.stdout
    assert not _holding(done.stdout, "/third") and not _holding(done.stdout, "/fourth"), done.stdout


def test_the_readable_summary_shows_how_many_of_each_status_code(tmp_path):
    """The hidden set holds the readable summary to its paths and requests only.

    Brief: "By default it prints a short summary I can read: how many requests there were, how many of each status
    code, and the most requested paths with how often each was asked for."
    """
    rows = ([line("/a", 200, 1)] * 5 + [line("/b", 404, 1)] * 3 + [line("/c", 500, 1)] * 2 + [line("/d", 301, 1)])
    done = run(write(tmp_path, rows), cwd=tmp_path)
    assert done.returncode == 0, (done.stderr + done.stdout)[-800:]
    for status, count in ((200, 5), (404, 3), (500, 2), (301, 1)):
        assert _has_number(_holding(done.stdout, str(status)), count), (status, done.stdout)
