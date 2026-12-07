"""A service's PUT or PATCH route is its update, whatever its handler is called.

Measured on one run: the brief asked for `PUT /notes/{id}`, the run's documents called it "update", and the product
served it as `app.put('/notes/:id', ...)` - every hidden test passed. The last-sprint check found no word "update" in
the code, called the brief undelivered, and the run spent an escalation and a second round of planning and reviews.
"""
from __future__ import annotations

import pytest

from app.analysis.integration_checks import _a_required_action_nothing_implements

BRIEF = "# Notes\n- Users can create, update and delete notes.\n"


def _problems(tmp_path, code):
    source = tmp_path / "notes" / "src"
    source.mkdir(parents=True)
    (source / "app.ts").write_text(code)
    return _a_required_action_nothing_implements([source / "app.ts"], tmp_path, BRIEF)


@pytest.mark.parametrize("code", [
    "app.post('/notes', h);\napp.put('/notes/:id', async (c) => c.json({}));\napp.delete('/notes/:id', h);\n",
    "@app.post('/notes')\ndef make(): ...\n@router.patch('/notes/{id}')\ndef change(): ...\n"
    "@app.delete('/notes/{id}')\ndef drop(): ...\n",
], ids=["put", "patch-in-another-language"])
def test_a_put_or_patch_route_is_the_update(tmp_path, code):
    assert _problems(tmp_path, code) == []


def test_a_service_with_no_such_route_still_lacks_it(tmp_path):
    problems = _problems(tmp_path, "app.post('/notes', h);\napp.get('/notes/:id', h);\napp.delete('/notes/:id', h);\n")
    assert len(problems) == 1 and "`update`" in problems[0]
