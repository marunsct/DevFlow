"""A mode whose output replaces another's is tested for the other output's absence, by the writer and its reviewer.

Measured on two runs, both false acceptances of one brief: a mode's output was given in place of another's, the
locked test checked only that the mode's own part was there, and a product that printed both passed it.
"""
from __future__ import annotations

from app.acceptance import requests
from app.agents import acceptance_reviewer

RULE = "a test of that mode also checks the other output is absent"


def test_the_reviewer_is_told():
    assert RULE in acceptance_reviewer._SYSTEM_PROMPT


def test_the_writer_s_request_tells_it(tmp_path):
    said = str(requests.build_author_request(tmp_path, []))
    assert RULE in said and "whole set of keys or lines" in said
