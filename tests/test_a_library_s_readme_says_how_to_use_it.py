"""A library's README says how to use it - an example that imports it and calls it - not how to start it (OR.5).

Measured on one library release (handoff 0.83): the specification's contract was written `AC-1 import textkit;
textkit.slugify('Hello, World!') -> 'hello-world'`, no example was read from it, and the README the harness completed
said how to install and test the package under "Running it", never how to call it. The scorer asked how to start it,
and the release's own check was content with the install and test commands. Now the locked call lines are the README's
examples, the release asks a library's README for an example that uses it by name, and the scorer asks the same.
"""
from __future__ import annotations

import importlib.util
import os
import re
from pathlib import Path
from unittest import mock

import pytest

from app.acceptance import interface_contract as ic
from app.acceptance import suite
from app.stacks import contract, pack_named, release_docs

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
ON = {"RELEASE_DOCS_REQUIRED": "on"}
LINES = [
    "AC-1 import textkit; textkit.slugify('Hello, World!') -> 'hello-world'",
    "AC-3 import textkit; textkit.truncate('hello', 2) raises ValueError",
]
#: What the harness wrote for that release: how to install and test it, nothing of how to call it.
INSTALL_AND_TEST_ONLY = """# Text Toolkit Library (package: textkit)

## Running it

From this directory:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install --quiet --disable-pip-version-check -r requirements.txt -r requirements-dev.txt
```

## Testing it

```sh
.venv/bin/python -m pytest tests -q --junitxml=test-results/unit.xml
```
"""


@pytest.fixture
def library(tmp_path, monkeypatch):
    (tmp_path / "text-toolkit" / "textkit").mkdir(parents=True)
    (tmp_path / "text-toolkit" / "textkit" / "__init__.py").write_text("")
    contract.write(tmp_path, pack_named("python-library"), "text-toolkit", "Text Toolkit", "textkit")
    state: dict = {}
    monkeypatch.setattr(suite, "_state", lambda root: state)
    monkeypatch.setattr(suite, "_save_state", lambda root, data: state.update(data))
    ic.record_at_lock(tmp_path, LINES)
    return tmp_path


def _readme(root: Path) -> Path:
    return root / "text-toolkit" / "README.md"


def test_the_readme_the_harness_completes_shows_the_contract_s_calls(library):
    with mock.patch.dict(os.environ, ON):
        assert release_docs.complete_the_handoff(library) == ["text-toolkit/README.md"]
        lacks = release_docs.what_the_handoff_lacks(library)

    text = _readme(library).read_text()
    assert "## Using it" in text
    assert "import textkit; textkit.slugify('Hello, World!')  # -> 'hello-world'" in text
    # Only what succeeds is an example of use (LF.2154).
    assert "textkit.truncate('hello', 2)" not in text
    assert "```sh\nimport textkit" not in text
    assert lacks == []


def test_a_library_readme_with_only_install_and_test_commands_says_nowhere_how_to_use_it(library):
    _readme(library).write_text(INSTALL_AND_TEST_ONLY)

    with mock.patch.dict(os.environ, ON):
        [lack] = release_docs.what_the_handoff_lacks(library)

    assert "how to use the library" in lack and "imports it by its name" in lack
    assert not BANNED.search(lack)


@pytest.mark.parametrize("example", [
    "```python\nimport textkit\nprint(textkit.slugify('A b'))\n```",
    "```python\nfrom textkit import slugify\n```",
    "    textkit.slugify('A b')",
])
def test_an_example_that_uses_it_by_name_is_enough(library, example):
    _readme(library).write_text(INSTALL_AND_TEST_ONLY + "\n## Using it\n\n" + example + "\n")

    with mock.patch.dict(os.environ, ON):
        assert release_docs.what_the_handoff_lacks(library) == []


def _score():
    path = Path(__file__).resolve().parents[1] / "scripts" / "bench" / "score.py"
    spec = importlib.util.spec_from_file_location("bench_score_library_readme", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _a_scored_library(root: Path, readme: str) -> Path:
    product = root / "text-toolkit"
    (product / "textkit").mkdir(parents=True)
    (product / "textkit" / "__init__.py").write_text("")
    (product / "README.md").write_text(readme)
    return product


def test_the_scorer_asks_a_library_s_readme_how_to_use_it(tmp_path):
    score = _score()
    bare = _a_scored_library(tmp_path / "a", INSTALL_AND_TEST_ONLY)
    used = _a_scored_library(tmp_path / "b", INSTALL_AND_TEST_ONLY + "\n```\ntextkit.slugify('A b')  # -> 'a-b'\n```\n")
    started = _a_scored_library(tmp_path / "c", INSTALL_AND_TEST_ONLY + "\nRun it with `make run`:\n\n```\nmake run\n```\n")

    assert score.handoff(bare, "library", "textkit")["handoff"]["readme_says_how_to_start"] is False
    assert score.handoff(used, "library", "textkit")["handoff"]["readme_says_how_to_start"] is True
    # Words about running it are no example of using it.
    assert score.handoff(started, "library", "textkit")["handoff"]["readme_says_how_to_start"] is False
    # A product that is started is still asked how to start it.
    assert score.handoff(started, "cli", "")["handoff"]["readme_says_how_to_start"] is True
