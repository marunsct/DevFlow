"""The ids and data attributes a script reaches for, against what pages declare.

One run is the first run of this harness to reach `complete`. It shipped a
to-do app that could not add a task and rendered nothing:

    app.js:    document.getElementById("task-form")
    index.html: <form id="add-task-form">

    app.js:    filterBtn.dataset.status
    index.html: <button id="filter-all" class="filter-button">

`getElementById` returns null, the `if (!form) return;` around it swallows that,
and `dataset.status` is `undefined`. Nothing throws. The architecture review,
the security review, three passing tests and the milestone review all accepted
it, because the tests exercised `addTask` and `loadTasks` directly and nothing
exercised the two files together.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.analysis.integration_checks import _hooks_javascript_reaches_for, _source_files


def _findings(tmp_path: Path, files: dict[str, str]) -> list[str]:
    for name, body in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")
    return _hooks_javascript_reaches_for(_source_files(tmp_path), tmp_path)


MEASURED_PAGE_HTML = """<!DOCTYPE html>
<html><body>
<form id="add-task-form"><input id="task-title"></form>
<div id="filters">
  <button id="filter-all" class="filter-button">All</button>
</div>
<ul id="task-list"></ul>
<script type="module" src="./app.js"></script>
</body></html>
"""


@pytest.mark.parametrize("script, hook", [
    ('const form = document.getElementById("task-form");\n', "task-form"),
    ("const s = btn.dataset.status;\n", "data-status"),
    ("const el = document.getElementById('task-list');\nconst found = el.querySelector('[data-status=\"done\"]');\n",
     "data-status"),
])
def test_a_hook_the_page_does_not_declare_is_reported(tmp_path: Path, script: str, hook: str) -> None:
    (finding,) = _findings(tmp_path, {"app/index.html": MEASURED_PAGE_HTML, "app/app.js": script})

    assert hook in finding


@pytest.mark.parametrize("files", [
    pytest.param({"app/app.js": 'document.getElementById("add-task-form");\ndocument.getElementById("task-list");\n'
                                'document.querySelector("#filter-all");\n'}, id="an id the page declares"),
    # A script that builds an element and names it does not need a page to.
    pytest.param({"app/app.js": 'const el = document.createElement("div");\nel.id = "toast";\n'
                                'document.getElementById("toast").textContent = "hi";\n'}, id="an id the script creates"),
    pytest.param({"app/app.js": "btn.dataset.taskId = task.id;\nconst id = btn.dataset.taskId;\n"},
                 id="a data attribute the script sets"),
    # `dataset.taskId` reads `data-task-id`; that is the platform's rule.
    pytest.param({"app/index.html": '<div id="a" data-task-id="1"></div>', "app/app.js": "const id = el.dataset.taskId;\n"},
                 id="a camel case dataset name maps to its attribute"),
    # One run's inline editing set `setAttribute('data-field', 'title')` and read `[data-field="title"]`, and was
    # reported as reading an attribute "which no HTML element sets", as a blocking finding against working code.
    pytest.param({"app/app.js": "const input = document.createElement('input');\ninput.setAttribute('data-field', 'title');\n"
                                "const found = el.querySelector('[data-field=\"title\"]');\n"},
                 id="an attribute set with setattribute then read by selector"),
    pytest.param({"app/app.js": "el.dataset.field = 'title';\nconst found = el.querySelector('[data-field=\"title\"]');\n"},
                 id="a dataset write then read by selector"),
    pytest.param({"app/app.js": "el.dataset.taskId = '1';\nconst found = el.querySelector('[data-task-id=\"1\"]');\n"},
                 id="a camel cased dataset write matches the dashed selector"),
    # React and Vue build their DOM from templates this cannot read, and a script-only page declares its own ids.
    pytest.param({"app/index.html": '<div class="root"></div><script src="./app.js"></script>',
                  "app/app.js": 'document.getElementById("anything");\n'}, id="a project with no html ids"),
    # A test may name an id it is about to create in a fixture.
    pytest.param({"app/app.test.mjs": 'document.getElementById("fixture-root");\n'}, id="a test file"),
])
def test_a_hook_the_page_or_the_script_provides_is_not_reported(tmp_path: Path, files: dict[str, str]) -> None:
    assert _findings(tmp_path, {"app/index.html": MEASURED_PAGE_HTML, **files}) == []
