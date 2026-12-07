"""The mutation probe changes the product's code in every language, never its tests and never a type's parameters.

Measured on one run (a Ruby service): the probe changed `spec/app_spec.rb` line 9 - an RSpec test file - and the
release reported that no test noticed. Its own skip list knew JavaScript's `.spec.` and a `tests/` folder, not Ruby's
`spec/` folder or `_spec.rb`; the harness's shared classifier already calls those tests.

Measured on a Rust run: `.rs` was not a source the probe knew, so it found nothing to change and the run had no
mutation score.
"""
from __future__ import annotations

import pytest

from app.acceptance.mutation import sites, source_files


def _project(tmp_path, files: dict[str, str]):
    for relative, text in files.items():
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return tmp_path


def test_test_files_of_any_language_are_never_changed(tmp_path):
    project = _project(tmp_path, {
        "app.rb": "def ok?(a, b)\n  a || b\nend\n",
        "spec/app_spec.rb": "it 'x' do\n  expect(ok?(true, false) || true).to be true\nend\n",
        "spec/spec_helper.rb": "x = 1 if true || false\n",
        "lib/store.rb": "def keep(a)\n  a && true\nend\n",
    })

    assert {p.relative_to(tmp_path).as_posix() for p in source_files(project)} == {"app.rb", "lib/store.rb"}


@pytest.mark.parametrize("name, code", [
    ("src/storage.rs", "pub fn find(notes: Vec<Note>, id: u64) -> Option<Note> {\n    notes.into_iter().find(|n| n.id == id)\n}\n"),
    ("Storage.cs", "public Note? Find(List<Note> notes, long id) {\n    return notes.Find(n => n.Id == id);\n}\n"),
], ids=["rust", "csharp"])
def test_its_comparison_is_changed_and_its_type_parameters_are_not(tmp_path, name, code):
    project = _project(tmp_path, {name: code})

    found = sites(source_files(project), project)

    changed = {(site["file"], site["line"]) for site in found}
    assert (name, 2) in changed
    assert all(site["line"] != 1 for site in found)  # the signature's `<` opens type parameters
