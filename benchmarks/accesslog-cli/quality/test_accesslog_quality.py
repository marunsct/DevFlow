"""Quality tests for the accesslog-cli benchmark (held out, first contact): the brief's stated rules at their edges."""

from conftest import a_short_error, line, run, summary, top, write


def test_paths_asked_for_equally_often_go_in_alphabetical_order(tmp_path):
    """'paths asked for equally often go in alphabetical order.'"""
    paths = ["/zebra", "/mango", "/apple", "/top", "/zebra", "/mango", "/apple", "/top", "/top"]
    found = summary(tmp_path, [line(p) for p in paths])
    assert top(found) == [("/top", 3), ("/apple", 2), ("/mango", 2), ("/zebra", 2)], found


def test_a_top_that_is_not_a_whole_number_of_one_or_more_is_a_short_error(tmp_path):
    """'If ... `--top` is not a whole number of 1 or more, print a short message to the error output and stop with a
    non-zero exit code, not a Python traceback.'"""
    log = write(tmp_path, [line("/a"), line("/b")])
    for value in ("0", "-1", "abc", "2.5"):
        done = run(log, "--top", value, cwd=tmp_path)
        assert a_short_error(done), (value, done.returncode, done.stderr[-300:])


def test_an_empty_file_gives_a_summary_of_nothing(tmp_path):
    """'how many requests there were, how many of each status code, and the most requested paths' - none of each."""
    found = summary(tmp_path, "")
    assert (found["requests"], found["skipped"], found["bytes"], found["statuses"], found["top_paths"]) == (
        0, 0, 0, {}, []), found


def test_empty_lines_are_ignored_and_not_counted_as_skipped(tmp_path):
    """'Empty lines are simply ignored and are not counted as skipped.'"""
    found = summary(tmp_path, "\n" + line("/x") + "\n\n\n" + line("/y") + "\n\n")
    assert found["requests"] == 2 and found["skipped"] == 0, found
