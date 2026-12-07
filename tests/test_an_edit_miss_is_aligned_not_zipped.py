"""An edit whose `find` nearly matches is told what differs, counted by alignment rather than by position.

Comparing line 1 to line 1, line 2 to line 2 holds only while the two texts stay in step: one inserted line makes
every later line look different. Measured on one run: `specialist_testing_1` sent a 31-line passage against a 29-line
file that had gained two import lines at the top, and was told 21 lines differed. Two did. It sent the same passage
twice more and finished the stage without making the edit.
"""

from __future__ import annotations

import pytest

from app.tools.repository import RepositoryToolError, edit_approved_artifact

FILE = """// addTask.test.js
import assert from 'assert';
import { addTask } from '../app.js';
global.localStorage = { _store: new Map() };
let tasks = [];
tasks = addTask('t', 'd', tasks);
assert.strictEqual(tasks.length, 1);
"""

#: The file's passage still carrying the CommonJS line the file no longer has - the shape that cost three calls.
SENT = FILE.replace("import assert from 'assert';\nimport { addTask } from '../app.js';\n",
                    "const { addTask } = require('../app.js');\n")


def _refusal(tmp_path, find: str) -> str:
    (tmp_path / "p").mkdir()
    (tmp_path / "p" / "t.js").write_text(FILE, encoding="utf-8")
    with pytest.raises(RepositoryToolError) as caught:
        edit_approved_artifact(tmp_path, "p/t.js", find, "x = 1;\n")
    return str(caught.value)


def test_an_insertion_does_not_make_every_later_line_differ(tmp_path):
    message = _refusal(tmp_path, SENT)

    assert "These lines differ" in message
    assert len([line for line in message.splitlines() if line.strip().startswith("you ")]) <= 3
    assert "require('../app.js')" in message and "import assert from 'assert';" in message


@pytest.mark.parametrize("find, said", [
    pytest.param(FILE.replace("let tasks = [];\n", "let tasks = [];\nconst extra = require('node:util');\n"),
                 ["const extra = require('node:util');", "not in the file"], id="a line the file does not have"),
    pytest.param(FILE.replace("let tasks = [];\n", ""), ["you left out:  let tasks = [];   (line 5)"],
                 id="a line the passage left out"),
    pytest.param(FILE.replace("let tasks = [];", "// let tasks = [];"), ["you sent:  // let tasks = [];"],
                 id="one wrong character"),
])
def test_a_near_miss_names_the_line_that_differs(tmp_path, find, said):
    message = _refusal(tmp_path, find)

    assert "These lines differ" in message
    assert all(part in message for part in said)


def test_an_unrelated_passage_is_not_diffed_line_by_line(tmp_path):
    """Below the similarity floor the two are different passages, not a near miss."""
    message = _refusal(tmp_path, "def python_function():\n    return 42\n")

    assert "These lines differ" not in message
