"""A styled id the script builds is not a dead rule.

`_dangling_id_selectors` reports a stylesheet rule for an element id nothing declares. It meant to count an id the
script creates, and looked for CSS `#name` - which a script never writes (`node.id = 'x'`,
`setAttribute('id', 'x')`, `innerHTML = '<div id="x">'`), so every element built at runtime read as undeclared; and it
read only `.js`, `.mjs` and `.cjs`, so a product written in `.ts` had none of its ids counted.

The true positive comes from one completed run: sprint 2 planned a notice shown when storage is unavailable,
`style.css` got `#error-notice`, and `error-notice` appears in no other file - the feature was styled and never built.
"""

from __future__ import annotations

import pytest

from app.analysis.integration_checks import (
    _dangling_id_selectors,
    _source_files,
)

A_PAGE = (
    '<!doctype html><html><head><link rel="stylesheet" href="style.css"></head>'
    '<body><ul id="tasks"></ul>'
    '<script type="module" src="./app.js"></script></body></html>'
)

A_STYLESHEET = "#tasks { margin: 0; }\n#error-notice { color: red; }\n"


@pytest.fixture
def a_project(tmp_path):
    def _build(script: str, script_name: str = "app.js"):
        project = tmp_path / "app"
        project.mkdir(exist_ok=True)
        (project / "index.html").write_text(A_PAGE)
        (project / "style.css").write_text(A_STYLESHEET)
        (project / script_name).write_text(script)
        return tmp_path

    return _build


def _flags_the_notice(root):
    return any(
        "error-notice" in problem for problem in _dangling_id_selectors(_source_files(root), root)
    )


class TestEveryWayAScriptGivesAnElementAnId:
    @pytest.mark.parametrize(
        "script",
        [
            "const n = document.createElement('div'); n.id = 'error-notice';",
            "const n = document.createElement('div');\nn.id = \"error-notice\";",
            "el.setAttribute('id', 'error-notice');",
            "el.setAttribute(\"id\", \"error-notice\");",
            "document.body.innerHTML = `<div id=\"error-notice\">oops</div>`;",
            "container.insertAdjacentHTML('beforeend', '<p id=\"error-notice\"></p>');",
            "document.querySelector('#error-notice').hidden = false;",
        ],
    )
    def test_the_rule_is_not_called_dead(self, a_project, script):
        root = a_project(script)

        assert not _flags_the_notice(root), script

    def test_reading_an_element_is_not_creating_one(self, a_project):
        """`getElementById` does not declare an id, and must not count as doing so.

        If nothing creates `#error-notice`, the rule really is dead - and the
        script is also looking for an element that will never be there, which
        `_dangling_script_hooks` reports separately and grades as breaking. This
        check must not give that away.
        """
        root = a_project("const notice = document.getElementById('error-notice');")

        assert _flags_the_notice(root)

    @pytest.mark.parametrize(
        "name", ["app.js", "app.mjs", "app.cjs", "app.ts", "app.tsx", "app.jsx"]
    )
    def test_the_script_is_read_whatever_it_is_written_in(self, a_project, name):
        """`.ts` was not read at all, so none of its ids counted."""
        root = a_project("const n = document.createElement('div'); n.id = 'error-notice';", name)

        assert not _flags_the_notice(root), name


class TestTheFindingThatIsReal:
    def test_an_id_nothing_creates_is_reported_with_both_readings(self, a_project):
        """The measured `#error-notice`: styled, and in no other file. A dead rule and an unbuilt element need
        different fixes, and "no HTML element declares it" was only half of what it looked at."""
        root = a_project("document.getElementById('tasks').textContent = 'x';")

        problems = _dangling_id_selectors(_source_files(root), root)

        (problem,) = [p for p in problems if "error-notice" in p]
        assert "no page declares it" in problem and "no script creates it" in problem
        assert "never applies" in problem and "never built" in problem
        assert not any("`#tasks`" in p for p in problems), "an id the page declares is silent"


class TestOtherStylesheetFormats:
    @pytest.mark.parametrize("name", ["style.css", "style.scss", "style.sass"])
    def test_a_preprocessed_stylesheet_is_read_too(self, tmp_path, name):
        """The class check beside this one already read these."""
        project = tmp_path / "app"
        project.mkdir()
        (project / "index.html").write_text(A_PAGE)
        (project / name).write_text(A_STYLESHEET)
        (project / "app.js").write_text("document.getElementById('tasks');")

        assert _flags_the_notice(tmp_path), name
