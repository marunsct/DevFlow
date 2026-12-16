"""A product that says "remove" implements what a document calls "delete" (LF.2260).

Measured on one run: the brief asked that entries can be removed, the specification described its test flow as proving
"ordering, delete, entries surviving a reload", and the product's one control said "Remove". The final brief check read
`delete` from the specification, looked for `delete` or `destroy` in the product, found neither under its wording, and held
a product passing every hidden test as not deliverable. The table already read `remove` as satisfied by `delete`, not the
other way round.
"""
from __future__ import annotations

from app.analysis.integration_checks import _a_required_action_nothing_implements, _source_files


def _project(tmp_path, spec_line: str, source: str):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "technical_specification.md").write_text(spec_line)
    app = tmp_path / "app"
    app.mkdir()
    (app / "main.js").write_text(source)
    return tmp_path


def test_a_document_saying_delete_is_met_by_a_product_that_says_remove(tmp_path):
    root = _project(tmp_path, "- Users can add, delete and reload entries.\n",
                    "export const addEntry = (e) => e;\nexport const removeEntry = (id) => id;\n")

    assert _a_required_action_nothing_implements(_source_files(root), root, "") == []


def test_a_product_with_no_way_to_remove_or_delete_is_still_caught(tmp_path):
    root = _project(tmp_path, "- Users can add, delete and reload entries.\n", "export const addEntry = (e) => e;\n")

    said = _a_required_action_nothing_implements(_source_files(root), root, "")

    assert said and "delete" in " ".join(str(x) for x in said)
