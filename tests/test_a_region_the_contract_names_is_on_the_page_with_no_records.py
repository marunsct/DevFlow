"""A list, table or region the interface contract names is on its page in every state, with no records too (LF.2144).

Measured on a medium full-stack run's workspace, copied and run again without a model: the contract named
`page /<path> region "<Name> list"`, the page gave that name to an element with the role `list`, and drew no such
element while there were no records. Ten locked page tests found nothing, and the fix loop never saw why: the suite's
own faults failed those tests first. The page check's round now compares the contract's record-holding elements with
the page as it first loads and with the page's code, and raises a defect for the page's builder.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace

from app.acceptance import suite
from app.acceptance.interface_contract import parse
from app.analysis import page_regions
from app.graph import acceptance_nodes
from app.stacks import contract, pack_named

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

CONTRACT = [
    'AC-3 page /notes heading "Notes"',
    'AC-3 page /notes textbox "Search notes"',
    'AC-3 page /notes region "Note list"',
    'AC-1 page /login textbox "Email"',
]

#: The page as the measured one was built: the name on a `list`, and nothing at all while there are no records.
NAMED_ON_A_LIST = """export default function Notes({ notes }) {
  return (
    <main>
      <h1>Notes</h1>
      <input aria-label="Search notes" />
      {notes.length === 0 ? (
        <div role="status"><p>No notes yet</p></div>
      ) : (
        <div className="notes-list" role="list" aria-label="Note list">
          {notes.map((note) => <article key={note.id}>{note.title}</article>)}
        </div>
      )}
    </main>
  );
}
"""

#: The right role, but drawn only once there are records.
A_REGION_ONLY_WITH_RECORDS = NAMED_ON_A_LIST.replace(
    '<div className="notes-list" role="list" aria-label="Note list">', '<section aria-label="Note list">'
).replace("        </div>\n      )}", "        </section>\n      )}")

#: Kept: the region is there in every state and holds the words shown when there is nothing yet.
KEPT = """export default function Notes({ notes }) {
  return (
    <main>
      <h1>Notes</h1>
      <input aria-label="Search notes" />
      <section aria-label="Note list">
        {notes.length === 0 ? <p role="status">No notes yet</p> : <ul>{notes.map((n) => <li key={n.id}>{n.title}</li>)}</ul>}
      </section>
    </main>
  );
}
"""

#: The page check's tree (Playwright's `ariaSnapshot`) of the view with no records, without the region.
EMPTY_VIEW = """- main:
  - heading "Notes" [level=1]
  - textbox "Search notes"
  - status:
    - paragraph: No notes yet"""
EMPTY_VIEW_KEPT = """- main:
  - heading "Notes" [level=1]
  - textbox "Search notes"
  - region "Note list":
    - status: No notes yet"""
#: The page check's own page sent a visitor to sign in first: nothing of the region's view is shown.
SIGN_IN_SCREEN = """- heading "Sign in" [level=1]
- textbox "Email"
- textbox "Password\""""


def _a_page_product(root: Path, code: str, shows: str) -> None:
    contract.write(root, pack_named("browser-react"), "notes", "Notes")
    page = root / "notes" / "src" / "pages" / "Notes.jsx"
    page.parent.mkdir(parents=True)
    page.write_text(code)
    saved = root / suite.RESULT_FILE
    saved.parent.mkdir(parents=True, exist_ok=True)
    saved.write_text(json.dumps({"ran": True, "shows": shows}))


def _state(root: Path) -> dict:
    return {"repository": SimpleNamespace(root_path=str(root)),
            "technical_specification": SimpleNamespace(interface_contract=CONTRACT, interface_design=[])}


def _raised(root: Path) -> list:
    return [d for d in acceptance_nodes.interface_defects(_state(root)) if "Note list" in d.description]


def test_a_region_named_on_an_element_of_another_role_is_a_defect_even_behind_a_sign_in(tmp_path):
    """The measured case: the region's view is behind a sign-in, so only the code can tell."""
    _a_page_product(tmp_path, NAMED_ON_A_LIST, SIGN_IN_SCREEN)

    raised = _raised(tmp_path)

    assert len(raised) == 1 and raised[0].severity == "major" and raised[0].owner == "ui_ux"
    assert 'region "Note list"' in raised[0].description and "AC-3" in raised[0].description
    assert "role list" in raised[0].actual_behavior
    assert "notes/src/pages/Notes.jsx:9" in raised[0].actual_behavior
    assert raised[0].affected_files == ["notes/src/pages/Notes.jsx"]


def test_a_region_missing_from_its_view_with_no_records_is_a_defect(tmp_path):
    _a_page_product(tmp_path, A_REGION_ONLY_WITH_RECORDS, EMPTY_VIEW)

    raised = _raised(tmp_path)

    assert len(raised) == 1
    assert "not on the page as it first loads" in raised[0].actual_behavior
    assert 'heading "Notes"' in raised[0].actual_behavior
    assert "never to a region" not in raised[0].actual_behavior


def test_a_region_on_its_view_in_every_state_raises_nothing(tmp_path):
    _a_page_product(tmp_path, KEPT, EMPTY_VIEW_KEPT)

    assert _raised(tmp_path) == []


def test_a_view_the_page_check_never_reached_is_not_judged_from_its_tree(tmp_path):
    """Behind a sign-in, a region with the right role in the code is not called missing."""
    _a_page_product(tmp_path, A_REGION_ONLY_WITH_RECORDS, SIGN_IN_SCREEN)

    assert _raised(tmp_path) == []


def test_the_defect_s_own_words_avoid_the_banned_words(tmp_path):
    _a_page_product(tmp_path, NAMED_ON_A_LIST, EMPTY_VIEW)

    raised = _raised(tmp_path)[0]

    fixed = [raised.expected_behavior, raised.reproduction_steps, raised.description.split(":", 1)[0]]
    assert all(not BANNED.search(text) for text in fixed)


def _checks(*lines: str) -> list:
    return parse(list(lines))[0]


def test_a_component_or_a_region_named_by_reference_is_not_judged_from_the_code():
    """Neither a component (its role is its own) nor `aria-labelledby` can be read as a missing region."""
    checks = _checks('AC-3 page /notes region "Note list"')
    component = [("Notes.jsx", '<NoteList aria-label="Note list" items={notes} />')]
    by_reference = [("Notes.jsx", '<section aria-labelledby="h"><h2 id="h">Note list</h2>'
                                  '<ul aria-label="Note list"></ul></section>')]

    assert page_regions.not_kept(checks, "", component) == []
    assert page_regions.not_kept(checks, "", by_reference) == []


def test_a_cut_short_tree_does_not_call_the_region_missing():
    checks = _checks('AC-3 page /notes heading "Notes"', 'AC-3 page /notes region "Note list"')

    assert page_regions.not_kept(checks, EMPTY_VIEW, [], whole=False) == []
    assert len(page_regions.not_kept(checks, EMPTY_VIEW, [], whole=True)) == 1
