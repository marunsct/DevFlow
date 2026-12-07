"""A `replace_lines` on a manifest is mended where one comma or one kept bracket mends it, and otherwise refused as an edit.

Measured on one run: a fix stage replaced lines 8-9 of `package.json` - the `test` script and the `},` closing
`scripts` - and lost the comma after the brace. The refusal read "Refusing to write ... Send the file again as
complete, valid JSON", naming a line of a file the stage had never seen; the stage sent whole-file writes and then
tried to delete the manifest. Measured on another: lines 17-18 held the last devDependency and the `}` closing
`devDependencies`; the content was that dependency with a comma and one new one - no `}`. It was refused, and the
same call was sent again and refused the same way.
"""

from __future__ import annotations

import json
import shutil

import pytest

from app.tools.repository import RepositoryToolError, replace_approved_lines

SCRIPTS = '{\n  "name": "the-app",\n  "scripts": {\n    "test": "jest"\n  },\n  "devDependencies": {\n    "jest": "^29.7.0"\n  }\n}\n'
ONE_COMMA_SHORT = '    "test": "jest",\n    "test:e2e": "playwright test"\n  }'
DEPENDENCIES = '{\n  "name": "app",\n  "devDependencies": {\n    "jest": "^29.7.0",\n    "playwright": "^1.45.0"\n  }\n}\n'


def test_an_edit_no_comma_mends_is_refused_in_the_edit_s_own_words_with_what_the_range_held(tmp_path):
    (tmp_path / "package.json").write_text(SCRIPTS, encoding="utf-8")
    the_wrong_bracket = '    "test": "jest",\n    "test:e2e": "playwright test"\n  ],'

    with pytest.raises(RepositoryToolError) as caught:
        replace_approved_lines(tmp_path, "package.json", 4, 5, the_wrong_bracket)

    message = str(caught.value)
    assert message.startswith("Refusing to change 'package.json'")
    assert "Send the file again" not in message and "Fix `content` and send the edit again" in message
    assert ">    6 |   ]," in message and '     7 |   "devDependencies": {' in message
    assert "The lines this edit would have replaced, 4-5, hold:" in message and "     5 |   }," in message
    assert (tmp_path / "package.json").read_text(encoding="utf-8") == SCRIPTS


@pytest.mark.parametrize("content, said", [
    pytest.param(ONE_COMMA_SHORT + ",", "", id="valid as sent"),
    pytest.param(ONE_COMMA_SHORT, "a comma was added at the end of line 6", id="the measured edit, one comma short"),
])
def test_a_line_edit_that_keeps_or_needs_only_a_comma_to_keep_the_json_valid_is_applied(tmp_path, content, said):
    (tmp_path / "package.json").write_text(SCRIPTS, encoding="utf-8")

    result = replace_approved_lines(tmp_path, "package.json", 4, 5, content)

    written = json.loads((tmp_path / "package.json").read_text(encoding="utf-8"))
    assert written["scripts"] == {"test": "jest", "test:e2e": "playwright test"}
    assert result["status"] == "edited" and said in str(result)


def test_a_range_running_over_a_closing_bracket_its_content_leaves_out_keeps_the_bracket(tmp_path):
    (tmp_path / "package.json").write_text(DEPENDENCIES, encoding="utf-8")
    content = '    "playwright": "^1.45.0",\n    "http-server": "^14.1.1"\n'

    result = replace_approved_lines(tmp_path, "package.json", 5, 6, content, expect_start='    "playwright": "^1.45.0"')

    written = json.loads((tmp_path / "package.json").read_text(encoding="utf-8"))
    assert written["devDependencies"] == {"jest": "^29.7.0", "playwright": "^1.45.0", "http-server": "^14.1.1"}
    assert "Replaced lines 5-5" in result["detail"] and "Kept: }" in result["detail"]


def test_content_that_closes_the_bracket_itself_is_left_to_the_comma_repair(tmp_path):
    (tmp_path / "package.json").write_text(DEPENDENCIES, encoding="utf-8")
    content = '    "playwright": "^1.45.0"\n    "http-server": "^14.1.1"\n  }\n'

    result = replace_approved_lines(tmp_path, "package.json", 5, 6, content)

    written = json.loads((tmp_path / "package.json").read_text(encoding="utf-8"))
    assert written["devDependencies"]["http-server"] == "^14.1.1"
    assert "Kept:" not in result["detail"]


def test_an_edit_that_stays_broken_is_still_refused(tmp_path):
    (tmp_path / "package.json").write_text(DEPENDENCIES, encoding="utf-8")

    with pytest.raises(RepositoryToolError):
        replace_approved_lines(tmp_path, "package.json", 5, 6, '    "playwright": "^1.45.0",\n    "http-server": \n')

    assert (tmp_path / "package.json").read_text(encoding="utf-8") == DEPENDENCIES


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_a_closing_bracket_left_out_of_code_is_kept_too(tmp_path):
    (tmp_path / "math.js").write_text("export function add(a, b) {\n  return a + b;\n}\n\nexport const x = 1;\n",
                                      encoding="utf-8")

    result = replace_approved_lines(tmp_path, "math.js", 2, 3, "  const sum = a + b;\n  return sum;\n")

    assert (tmp_path / "math.js").read_text(encoding="utf-8") == (
        "export function add(a, b) {\n  const sum = a + b;\n  return sum;\n}\n\nexport const x = 1;\n")
    assert "Kept: }" in result["detail"]
