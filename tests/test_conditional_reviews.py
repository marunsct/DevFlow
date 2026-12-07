"""A sprint is reviewed for security, and for how it keeps data, whenever it changed code - in any language.

The reviews were skipped unless a JavaScript, Python, HTML or JSON file had
changed, so a product in any other language - or a sprint that changed only a
container definition, a shell script or a CI pipeline - was never reviewed at
all; and the review of how data is kept ran only when a file's name happened
to contain "db", "store", "model" or the like. Only a sprint that changed
nothing but prose, styles and images skips them now.
"""

from __future__ import annotations

import pytest

from app.graph.workflow import _changes_any_code


@pytest.mark.parametrize("files", [
    ["api/handlers.go"], ["src/main/java/app/Store.java"], ["app/models.rb"], ["src/lib.rs"],
    ["public/index.php"], ["Dockerfile"], [".github/workflows/ci.yml"], ["scripts/deploy.sh"],
    ["app/src/app.js"], ["db/migrations/001.sql"], ["docs/notes.md", "app/server.py"],
])
def test_code_in_any_language_is_reviewed(files):
    assert _changes_any_code(files)


@pytest.mark.parametrize("files", [[], ["README.md"], ["app/styles.css", "docs/guide.md", "img/logo.png"]])
def test_prose_styles_and_images_are_not(files):
    assert not _changes_any_code(files)
