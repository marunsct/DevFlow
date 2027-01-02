"""A document sent with no block around it is the file, and a file its own reply takes back in part is asked for again
(LF.2609).

Measured over 18,463 stored drafting replies: 23 documents came with no block around them and one of their examples was
taken for the file (188 characters of 8,439 in one); 8 replies gave the whole file, then named a fault in it and wrote
only the corrected part, and the faulty file was saved.
"""
from __future__ import annotations

import re
from types import SimpleNamespace

import pytest

from app.agents.principal_architect import TechnicalSpecificationOutput
from app.agents.technical_lead import SpecialistTask
from app.graph import drafting

BANNED = re.compile(r"\b(task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

DOCUMENT = """# Table digest

Summarises one table file, from a path or from standard input, and prints one line for each column.

## Usage

```sh
digest data.csv
```

## Exit codes

- 0: the summary is printed
- 2: the file cannot be read

```
digest: cannot read 'data.csv'
```

It writes no file and keeps nothing between runs.
"""

FAULTY = '''"""Reads the table."""


def rows(path):
    with open(path) as file:
        return list(csv.reader(file))


def count(path):
    return len(rows(path))


def first(path):
    return rows(path)[0]
'''
WHOLE = FAULTY.replace('"""\n\n\n', '"""\nimport csv\n\n\n', 1)
TAKEN_BACK = f"```python\n{FAULTY}```\n\nNote: `csv` is not imported above. Corrected import block:\n\n```python\nimport csv\n```"


class _Model:
    """Answers with each reply in turn, and keeps what it was sent."""

    def __init__(self, *replies: str):
        self.replies, self.sent = list(replies), []

    def invoke(self, messages):
        self.sent.append([str(message.content) for message in messages])
        return SimpleNamespace(content=self.replies.pop(0))


def _drafted(tmp_path, path: str, *replies: str) -> tuple[dict[str, str], _Model]:
    model, written = _Model(*replies), {}
    order = SpecialistTask(specialist_role="backend", task_description="Write it", acceptance_criteria=["it is there"],
                           files=[path])
    drafting.draft_work_orders(
        [order], TechnicalSpecificationOutput(product_scope="A digest.", file_plan=[f"{path} - a file"]), None,
        str(tmp_path), model, write=lambda root, name, content: written.setdefault(name, content))
    return written, model


def test_a_document_with_no_block_around_it_is_the_file_and_not_its_example(tmp_path):
    written, _ = _drafted(tmp_path, "digest/README.md", DOCUMENT)
    assert written == {"digest/README.md": DOCUMENT}


@pytest.mark.parametrize("reply", [
    # A heading of the reply's own over the file.
    f"# The file\n\n```python\n{WHOLE}```\n",
    # Little code under much talk, for a file that is no document.
    "# The file\n\n" + "It is short because the package needs nothing more. " * 20 + f"\n\n```python\n{WHOLE}```\n",
])
def test_code_under_a_heading_of_the_reply_s_own_is_still_the_code(tmp_path, reply):
    written, _ = _drafted(tmp_path, "digest/reader.py", reply)
    assert written == {"digest/reader.py": WHOLE}


def test_a_document_in_a_block_under_much_talk_is_still_the_block(tmp_path):
    talk = "# About this file\n\n" + "It says how the program is run and what it answers. " * 40
    written, _ = _drafted(tmp_path, "digest/README.md", f"{talk}\n\n```markdown\n{DOCUMENT}```\n")
    assert written == {"digest/README.md": DOCUMENT}


def test_a_file_its_reply_takes_back_in_part_is_asked_for_again_whole(tmp_path):
    written, model = _drafted(tmp_path, "digest/reader.py", TAKEN_BACK, f"```python\n{WHOLE}```")
    assert written == {"digest/reader.py": WHOLE}
    told = model.sent[1][-1]
    assert "`csv` is not imported above" in told and "complete content of `digest/reader.py`" in told
    assert TAKEN_BACK in model.sent[1], "its own reply is in view"
    assert not BANNED.search(told)


def test_a_correction_told_without_a_block_is_asked_for_again_too(tmp_path):
    reply = f"```python\n{FAULTY}```\n\nOne correction to the block above: `csv` must be imported."
    written, _ = _drafted(tmp_path, "digest/reader.py", reply, f"```python\n{WHOLE}```")
    assert written == {"digest/reader.py": WHOLE}


@pytest.mark.parametrize("second", [TAKEN_BACK, "", "```python\nimport csv\n"])
def test_it_is_asked_again_once_and_the_file_given_is_then_saved(tmp_path, second):
    """The same again, nothing, or a reply cut off: the file is saved as it was before this was asked."""
    written, model = _drafted(tmp_path, "digest/reader.py", TAKEN_BACK, second)
    assert written == {"digest/reader.py": FAULTY}
    assert len(model.sent) == 2


@pytest.mark.parametrize("after", [
    "",
    "Two notes: the import list is the specification's, and a wrong path answers 2. Nothing else changed.",
    "Run it with:\n\n```sh\ndigest data.csv\n```",
    "The specification's rule on a wrong path is kept. If you would rather have it raise, say so.",
])
def test_a_file_with_notes_after_it_is_saved_at_once(tmp_path, after):
    written, model = _drafted(tmp_path, "digest/reader.py", f"```python\n{WHOLE}```\n\n{after}")
    assert written == {"digest/reader.py": WHOLE}
    assert len(model.sent) == 1
