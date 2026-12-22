"""A project title holding quotes or markup is pasted into scaffold files only in a form safe in any of them.

Measured on a sealed shakedown run: the intake named the project `Notes API (per the brief's title: "Product Brief:
Notes API")`. The Python service pack writes `app = FastAPI(title="{{title}}")`, so the scaffold's own `main.py`
had a syntax error, the smoke test failed in collection twice, and the run ended "not deliverable" before anything
was built. The same raw paste reaches string literals, HTML and comments in other packs.
"""
from __future__ import annotations

import pytest

from app.stacks import pack_named
from app.stacks.packs import ALL_PACKS

HOSTILE = 'Notes API (per the brief\'s title: "Product Brief: Notes API") <b>&</b> `x` {y} $z \\'


def _every_rendered_text(pack):
    texts = dict(pack.render("notes-api", HOSTILE))
    texts.update(pack.rendered_smoke_files("notes-api", HOSTILE))
    texts.update(pack.render_release_files("notes-api", HOSTILE))
    return texts


def test_the_python_service_scaffold_compiles_with_a_quoted_title():
    files = pack_named("python-http-api").render("notes-api", HOSTILE)

    compile(files["notes_api/main.py"], "notes_api/main.py", "exec")
    compile(files["notes_api/__init__.py"], "notes_api/__init__.py", "exec")


@pytest.mark.parametrize("pack", ALL_PACKS, ids=lambda pack: pack.name)
def test_no_scaffold_file_carries_a_quote_or_markup_character_from_the_title(pack):
    texts = _every_rendered_text(pack)

    carried = [path for path, text in texts.items() if "the brief" in text and (
        "brief's" in text or '"Product' in text or "<b>&</b>" in text or "`x`" in text or "{y}" in text
        or "$z" in text)]
    assert carried == []


def test_the_title_keeps_its_words():
    files = pack_named("python-http-api").render("notes-api", HOSTILE)

    assert "Notes API" in files["notes_api/main.py"]
    assert "Product Brief: Notes API" in files["notes_api/main.py"]
