"""What both Hono packs' guides tell a builder, each fact from a measured run that never started.

- No `Router`: the draft wrote `import { Router } from 'hono/router'` the way Express is written; Node stopped at start
  ("does not provide an export named 'Router'"), and two fixes were refused or reverted for importing one in turn.
- A handler returns its answer: `c.body('OK', ...)` built the answer and returned nothing, and every request failed in
  `@hono/node-server` with `res.body.getReader is not a function`; a later run returned a plain object, read as a
  response whose status is `ok` ("Invalid status code: ok").
"""
from __future__ import annotations

import re

import pytest

from app.graph.builder_facts import MOST_GUIDE_CHARACTERS
from app.stacks import packs  # noqa: F401 - registers the packs
from app.stacks import pack_named

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)


@pytest.mark.parametrize("name", ["node-hono-native-api", "node-hono-api"])
def test_the_guide_says_an_area_is_its_own_hono_and_a_handler_returns_its_answer(name):
    guide = pack_named(name).guide

    assert "new Hono()" in guide and "there is no `Router`" in guide
    assert "return c.json(" in guide and "res.body.getReader is not a function" in guide
    assert "a plain object" in guide and "Invalid status code" in guide
    assert len(guide) <= MOST_GUIDE_CHARACTERS
    assert not BANNED.search(guide)
