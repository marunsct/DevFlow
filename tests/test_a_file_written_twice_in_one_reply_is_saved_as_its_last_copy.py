"""A reply that writes a file, takes it back and writes it again gives the last copy (LF.2608).

Measured on a finished product: the README held the whole document twice with the model's words "Wait - I introduced a
typo" between. Over 18,463 stored drafting replies, 52 more were saved as the copy the model had just withdrawn, for
instance for an import it lacked, because that copy was the longer.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.agents.principal_architect import TechnicalSpecificationOutput
from app.agents.technical_lead import SpecialistTask
from app.graph import drafting
from app.graph.drafting import the_content_in

README = """# Table digest

Summarises one table file.

## Usage

```
digest data.csv
```

## Example

```json
{"rows": 3}
```

## Exit codes

- 0: the summary is printed
"""
WITH_A_TYPO = README.replace('{"rows": 3}', '{"rows": : 3}')

CODE = '''"""Reads the table."""
import csv


def rows(path):
    with open(path) as file:
        return list(csv.reader(file))


def count(path):
    return len(rows(path))
'''
#: Longer than the corrected file, as a withdrawn copy often is.
WITHDRAWN = CODE.replace("    return len(rows(path))\n", "    # a placeholder to be replaced below\n    return csvv.total(path)\n")


def _reply(*copies: str, language: str, words: str) -> str:
    return f"\n\n{words}\n\n".join(f"```{language}\n{copy}```" for copy in copies)


@pytest.mark.parametrize("words", ["Wait — I introduced a typo in the JSON example. Fix it.", "The corrected file:"])
def test_a_document_written_twice_is_its_last_copy(words):
    assert the_content_in(_reply(WITH_A_TYPO, README, language="markdown", words=words)) == README


def test_a_document_written_three_times_is_its_last_copy():
    reply = _reply(WITH_A_TYPO, README + "- 9: wrong\n", README, language="markdown", words="Wait, once more.")
    assert the_content_in(reply) == README


def test_code_taken_back_and_written_again_is_its_last_copy_though_the_first_is_longer():
    reply = _reply(WITHDRAWN, CODE, language="python", words="Wait — `csvv` is not a module. Corrected file:")
    assert the_content_in(reply) == CODE


def test_a_correction_that_adds_a_line_above_the_first_is_still_the_file():
    corrected = "from __future__ import annotations\n" + CODE
    longer = CODE + "\n\n# " + "left over " * 20 + "\n"
    assert the_content_in(_reply(longer, corrected, language="python", words="Corrected file:")) == corrected


def test_the_last_copy_is_what_a_drafted_file_is_written_with(tmp_path):
    reply = _reply(WITH_A_TYPO, README, language="markdown", words="Wait — a typo. Fix it.")
    order = SpecialistTask(specialist_role="backend", task_description="Document the program",
                           acceptance_criteria=["documented"], files=["digest/README.md"])
    written = {}

    drafting.draft_work_orders(
        [order], TechnicalSpecificationOutput(product_scope="A digest.", file_plan=["digest/README.md - the manual"]),
        None, str(tmp_path), SimpleNamespace(invoke=lambda messages: SimpleNamespace(content=reply)),
        write=lambda root, path, content: written.setdefault(path, content))

    assert written == {"digest/README.md": README}


@pytest.mark.parametrize("document", [
    # A changelog: the same headings under every release.
    "# Changes\n\n## 2.0\n\n### Added\n\n```\na\n```\n\n### Fixed\n\n## 1.0\n\n### Added\n\n```\na\n```\n\n### Fixed\n",
    # Its own first line quoted in an example.
    "# Notes\n\nA file begins with its title:\n\n```markdown\n# Notes\n```\n\nThen the text.\n",
    # The same heading and example over and over.
    "### Call\n\n```\nrun\n```\n\n### Call\n\n```\nrun\n```\n\n### Call\n\n```\nrun\n```\n",
    # A template shown after another example, beginning as the document does.
    "# Notes\n\n```sh\nnotes new\n```\n\nwrites:\n\n```markdown\n# Notes\n\nYour text.\n```\n\n## Keeping them\n\nIn a folder.\n",
])
def test_a_document_that_repeats_or_quotes_itself_is_saved_unchanged(document):
    assert the_content_in(f"```markdown\n{document}```\n") == document


def test_a_part_corrected_after_the_file_does_not_replace_the_file():
    reply = _reply(CODE, "def count(path):\n    return 0\n", language="python", words="That function should be:")
    assert the_content_in(reply) == CODE


def test_a_second_copy_that_was_never_finished_does_not_replace_the_first():
    begun = '"""Reads the table."""\nimport csv\n'
    assert the_content_in(_reply(CODE, begun, language="python", words="Wait, again:")) == CODE
