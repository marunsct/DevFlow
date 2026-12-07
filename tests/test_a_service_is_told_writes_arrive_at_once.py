"""A product that answers requests is told that writes arrive at the same moment and how a store keeps them all.

Measured: the quality sets found products that lost or merged records written at once - 20 of 67 runs of one family
and the first scored run of another - while every hidden test passed; three of four benchmark references did the same.
Across the language sweep, on one Java run three fix rounds never found the read-change-write race that the
concurrent-write probe had named.
"""

from __future__ import annotations

import re

import pytest

from app.stacks import contract, pack_named
from app.stacks.packs import ALL_PACKS

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
PACKS = {pack.name: pack for pack in ALL_PACKS}
SERVICES = sorted(name for name, pack in PACKS.items() if pack.kind == "http_api" and "DATA_DIR" in (pack.data_store or ""))


def _setup_block(tmp_path, name: str) -> str:
    contract.write(tmp_path, pack_named(name), "notes", "Notes")
    return contract.describe(tmp_path, with_reference_code=False)


@pytest.mark.parametrize("name, told", [("node-http-api", True), ("browser-javascript", False)],
                         ids=["a service", "a page the harness serves"])
def test_the_rule_reaches_the_kinds_that_serve_only(tmp_path, name, told):
    assert ("one request at a time" in _setup_block(tmp_path, name)) is told


def test_its_words_are_general_and_ban_the_product_s_nouns():
    assert not BANNED.search(contract.WRITES_AT_ONCE)


def test_there_are_service_packs_to_tell():
    assert len(SERVICES) >= 5


@pytest.mark.parametrize("name", SERVICES)
def test_the_data_guide_says_one_lock_for_the_read_the_change_and_the_write(name):
    said = " ".join(PACKS[name].data_store.split())
    assert "Requests arrive at once: read, change and write the store under one lock" in said
    assert "take a new record's id inside it" in said
    assert not BANNED.search(said)
