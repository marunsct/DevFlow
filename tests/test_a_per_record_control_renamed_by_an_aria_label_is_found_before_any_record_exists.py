"""A control the brief names, renamed by an `aria-label` in the page's code, is found before any record exists.

Measured on one run: the brief named an "Edit" and a "Delete" control on each record (and a "Done" box and "Save").
The product showed each with the brief's name as its text but set `aria-label` to the name plus the record's title
(`setAttribute('aria-label', `Edit ${...title}`)`), and `aria-label` replaces the accessible name. Three hidden
checks asking for the control named exactly "Edit" timed out or matched several, one quality check failed, and no
defect was raised: the renamed-control check reads only the page as loaded, where no record - and so no such
control - exists yet.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.acceptance import suite
from app.graph import acceptance_nodes

BANNED = ("task", "tasks", "to-do", "todo", "button", "click", "checkbox")

BRIEF = ('A text field labelled "Title" and a control named "Add".\n'
         'Each entry has a control named "Edit" and a control named "Delete".')
#: The page as loaded: no records yet, so no "Edit" or "Delete" control.
SHOWS = '- main:\n  - textbox "Title"\n  - button "Add"\n  - list\n'

PLAIN_DOM = (
    "function render(entry) {\n"
    "  const edit = document.createElement('button');\n"
    "  edit.textContent = 'Edit';\n"
    "  edit.setAttribute('aria-label', `Edit ${entry.title}`);\n"
    "  return edit;\n"
    "}\n"
)


def _product(root: Path, path: str, text: str) -> Path:
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    (root / path).write_text(text)
    return root


def _page_check(root: Path, brief: str = BRIEF, shows: str = SHOWS) -> list:
    """The page check's defects for a product in `root` whose page, as loaded, shows `shows`."""
    path = root / suite.RESULT_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"ran": True, "shows": shows}))
    return acceptance_nodes.interface_defects(
        {"repository": SimpleNamespace(root_path=str(root)), "document": SimpleNamespace(text=brief)})


def _renamed_in_code(root: Path, brief: str = BRIEF, shows: str = SHOWS) -> list:
    return [defect for defect in _page_check(root, brief, shows) if "aria-label" in defect.actual_behavior]


def test_a_plain_dom_override_is_raised_with_its_file_and_line(tmp_path) -> None:
    root = _product(tmp_path, "app/src/main.js", PLAIN_DOM)

    [defect] = _renamed_in_code(root)

    assert defect.owner == "ui_ux" and defect.severity == "major"
    assert defect.affected_files == ["app/src/main.js"]
    assert "app/src/main.js:4" in defect.actual_behavior
    assert "setAttribute('aria-label', `Edit ${entry.title}`)" in defect.actual_behavior
    assert '"Edit"' in defect.description and '"Delete"' not in defect.description


def test_a_jsx_binding_is_found_with_its_file_and_line(tmp_path) -> None:
    from app.analysis.interface_checks import controls_renamed_in_the_page_s_code

    _product(tmp_path, "web/src/Entry.jsx",
             "export function Entry({ t }) {\n"
             "  return <li>{t.title}<button aria-label={`Delete ${t.title}`}>Delete</button></li>;\n"
             "}\n")

    assert controls_renamed_in_the_page_s_code(BRIEF, SHOWS, tmp_path) == [
        ("Delete", "web/src/Entry.jsx:2",
         "return <li>{t.title}<button aria-label={`Delete ${t.title}`}>Delete</button></li>;"),
    ]


@pytest.mark.parametrize("line", [
    "<button :aria-label=\"`Edit ${t.title}`\">Edit</button>",
    "<button aria-label=\"Edit {t.title}\">Edit</button>",
    "<button [attr.aria-label]=\"'Edit ' + t.title\">Edit</button>",
    "edit.ariaLabel = 'Edit ' + entry.title;",
    "h('button', { 'aria-label': `Edit ${entry.title}` }, 'Edit')",
    "<button aria-label=\"Edit entry\">Edit</button>",
])
def test_the_common_spellings_of_a_longer_label_are_found(tmp_path, line) -> None:
    from app.analysis.interface_checks import controls_renamed_in_the_page_s_code

    _product(tmp_path, "app/page.html", f"<ul>\n  {line}\n</ul>\n")

    assert [(name, where) for name, where, _ in controls_renamed_in_the_page_s_code(BRIEF, SHOWS, tmp_path)] == [
        ("Edit", "app/page.html:2")]


@pytest.mark.parametrize("line", [
    "<button aria-label=\"Edit\">Edit</button>",
    "edit.setAttribute('aria-label', 'Edit');",
    "<button aria-label={`Archive ${t.title}`}>Archive</button>",
    "<button aria-label=\"Editor {t.title}\">Editor</button>",
    "<button aria-labelledby=\"Edit-{t.id}\">Edit</button>",
    "const found = list.querySelector(`[aria-label=\"Edit ${title}\"]`);",
])
def test_the_brief_s_name_exactly_or_a_name_the_brief_does_not_give_is_left_alone(tmp_path, line) -> None:
    from app.analysis.interface_checks import controls_renamed_in_the_page_s_code

    _product(tmp_path, "app/page.html", f"<ul>\n  {line}\n</ul>\n")

    assert controls_renamed_in_the_page_s_code(BRIEF, SHOWS, tmp_path) == []


def test_a_longer_name_the_brief_also_gives_is_that_name_exactly(tmp_path) -> None:
    from app.analysis.interface_checks import controls_renamed_in_the_page_s_code

    brief = 'Each entry has a control named "Edit" and a field labelled "Edit title".'
    _product(tmp_path, "app/page.html", '<input aria-label="Edit title">\n')

    assert controls_renamed_in_the_page_s_code(brief, SHOWS, tmp_path) == []


def test_a_name_the_page_already_shows_exactly_is_not_judged_again(tmp_path) -> None:
    from app.analysis.interface_checks import controls_renamed_in_the_page_s_code

    _product(tmp_path, "app/src/main.js", PLAIN_DOM)

    assert controls_renamed_in_the_page_s_code(BRIEF, SHOWS + '  - button "Edit"\n', tmp_path) == []


def test_the_product_s_own_tests_are_not_its_page(tmp_path) -> None:
    from app.analysis.interface_checks import controls_renamed_in_the_page_s_code

    _product(tmp_path, "app/tests/main.test.js", "el.setAttribute('aria-label', `Edit ${x}`);\n")

    assert controls_renamed_in_the_page_s_code(BRIEF, SHOWS, tmp_path) == []


def test_the_defect_s_words_name_no_product_and_no_control_kind(tmp_path) -> None:
    root = _product(tmp_path, "web/src/Entry.jsx",
                    "<li>{t.title}<button aria-label={`Delete ${t.title}`}>Delete</button></li>\n")

    [defect] = _renamed_in_code(root)

    written = defect.actual_behavior.split("web/src/Entry.jsx:1: ")[0]
    text = f"{defect.description} {defect.expected_behavior} {defect.reproduction_steps} {written}".lower()
    for word in BANNED:
        assert not re.search(rf"\b{word}\b", text), word
