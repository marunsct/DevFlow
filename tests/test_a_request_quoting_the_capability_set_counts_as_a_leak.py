"""The capability set (`benchmarks/<family>/capability/`) is held out as the hidden tests are: a stage request that
quotes one of its lines leaks it, so the replay set's leak scan reads it too. Before, only `*/hidden/**` was read."""

from pathlib import Path

from app.models import replay_set


def test_a_line_of_the_capability_set_is_among_the_lines_a_request_must_not_quote(tmp_path: Path) -> None:
    line = "assert most_common(words, top=3)[0] == (the_word, 12)"
    capability = tmp_path / "wordcount" / "capability"
    capability.mkdir(parents=True)
    (capability / "test_more.py").write_text(f"def test_the_most_common_word_comes_first():\n    {line}\n")

    assert line in replay_set.hidden_lines(tmp_path)
