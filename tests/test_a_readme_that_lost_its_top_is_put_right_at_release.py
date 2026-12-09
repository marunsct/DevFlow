"""A README's shape is checked and put right at release (LF.2103).

Measured on four of five delivered products: the README began with a blank line and a section from the middle (a
route's answers, `## Exit codes`); its title and overview were gone, headings stood empty ("Running the tests", "Note
shape"), and "Install test dependencies:" ran straight into the next heading. The handoff was scored whole, because
nothing read the README's shape.
"""
from __future__ import annotations

from app.stacks import release_docs

SPECIFICATION = """# Technical Specification - Table digest

## Product Scope
Table digest: a command-line program that reads one table file and prints a summary of its rows and columns.
Default output is readable text; `--json` prints the same summary as JSON.

Explicitly out of scope: merging files.

## Component Boundaries
- one module
"""

DAMAGED = """
## Exit codes

| Code | Meaning |
|------|---------|
| 0 | Success |
| 1 | The file cannot be read |

## Running the tests

Install test dependencies:

## Running it

```sh
# start it
python -m digest data.csv
```

### Note shape

## Errors

Every error is one line on stderr:

```
digest: error: cannot read 'x.csv'
```
"""


def _a_workspace(tmp_path, readme: str):
    (tmp_path / ".project-directory").write_text("csv-tool")
    (tmp_path / "csv-tool").mkdir()
    (tmp_path / "csv-tool" / "README.md").write_text(readme)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "technical_specification.md").write_text(SPECIFICATION)
    (tmp_path / "docs" / "product_intake.md").write_text("# Product Intake - Table digest\n## Users\n- me\n")
    return tmp_path / "csv-tool" / "README.md"


def test_the_damaged_shape_is_named():
    problems = " ".join(release_docs.structure_problems(DAMAGED))
    assert "title" in problems
    assert "`### Note shape`" in problems
    assert "`Install test dependencies:`" in problems
    assert "`## Exit codes`" not in problems and "`## Errors`" not in problems


def test_a_sound_readme_has_no_problem_and_a_block_s_lines_are_not_read_as_headings():
    sound = ("# Notes\n\nA notes service.\n\n## Routes\n\n### GET /notes\n\nAll notes.\n\n## Running it\n\n"
             "Start it:\n\n```sh\n# comment, not a heading\nsh start.sh\n```\n")
    assert release_docs.structure_problems(sound) == []


def test_a_readme_that_lost_its_top_gets_a_title_and_an_overview_and_loses_its_empty_sections(tmp_path):
    readme = _a_workspace(tmp_path, DAMAGED)

    written = release_docs.complete_the_handoff(tmp_path)

    text = readme.read_text()
    assert written == ["csv-tool/README.md"]
    assert text.startswith("# Table digest\n\nTable digest: a command-line program that reads one table file")
    assert "Explicitly out of scope" not in text, "the overview is the scope's first paragraph only"
    assert "## Running the tests" not in text and "### Note shape" not in text
    assert "Install test dependencies:" not in text
    for kept in ("## Exit codes", "| 1 | The file cannot be read |", "# start it\npython -m digest data.csv",
                 "Every error is one line on stderr:", "digest: error: cannot read 'x.csv'"):
        assert kept in text
    assert release_docs.structure_problems(text) == []


def test_a_readme_that_opens_with_its_own_words_gets_only_a_title(tmp_path):
    readme = _a_workspace(tmp_path, "Summarises a table file.\n\n## Running it\n\n```sh\nmake\n```\n")

    release_docs.complete_the_handoff(tmp_path)

    assert readme.read_text().startswith("# Table digest\n\nSummarises a table file.\n\n## Running it")


def test_a_sound_readme_is_left_as_it_is(tmp_path):
    sound = "# CSV tool\n\nSummarises a file.\n\n## Running it\n\n```sh\nmake\n```\n"
    readme = _a_workspace(tmp_path, sound)

    assert release_docs.complete_the_handoff(tmp_path) == []
    assert readme.read_text() == sound
