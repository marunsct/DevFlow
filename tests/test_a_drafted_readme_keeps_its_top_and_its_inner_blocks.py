"""A drafted Markdown file holding fenced blocks of its own is written whole (LF.2103).

Measured on four of five delivered products: the README, drafted in one call, began with a blank line and a section from
the middle (`## Exit codes`); its title and overview were gone, and a heading stood empty where an inner block had begun
("Running the tests", "Install test dependencies:"). The reply's first inner fence was read as the end of the file, and
the longer of the two halves was written.
"""
from __future__ import annotations

from app.graph.drafting import the_content_in

README = (
    "# Table digest\n"
    "\n"
    "Summarises one table file.\n"
    "\n"
    "## Running the tests\n"
    "\n"
    "Install test dependencies:\n"
    "\n"
    "```sh\n"
    "pip install -r requirements-dev.txt\n"
    "```\n"
    "\n"
    "## Exit codes\n"
    "\n"
    "| Code | Meaning |\n"
    "|------|---------|\n"
    "| 0 | Success: the summary is printed |\n"
    "| 1 | The file cannot be read as CSV |\n"
    "| 2 | Usage error: missing argument or unknown option |\n"
    "\n"
    "```\n"
    "$ python -m digest data.csv\n"
    "Rows: 3\n"
    "```\n"
)


def test_a_readme_labelled_markdown_is_written_whole_with_its_inner_blocks():
    reply = f"Here is the file:\n\n```markdown\n{README}```\n"
    assert the_content_in(reply) == README


def test_a_readme_in_an_unlabelled_block_keeps_its_top_when_its_inner_blocks_name_a_language():
    body = README.split("\n```\n$ python")[0] + "\n"
    reply = f"```\n{body}```\n"
    content = the_content_in(reply)
    assert content.startswith("# Table digest\n")
    assert "pip install -r requirements-dev.txt" in content and "## Exit codes" in content


def test_a_block_fenced_longer_than_its_inner_blocks_closes_only_at_its_own_length():
    reply = f"````md\n{README}````\n"
    assert the_content_in(reply) == README


def test_code_with_no_inner_block_is_read_as_before():
    assert the_content_in("Sure:\n```python\ndef a():\n    return 1\n```\nThat is all.") == "def a():\n    return 1\n"
