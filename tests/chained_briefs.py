"""A brief past the measured envelope and the two small parts it cuts into, for the chained-parts tests.

Together the brief is red (28 numbered criteria, and a page with its own service and accounts); each part alone is
green (15 and 13 criteria; the first names no page, the second no service).
"""
from __future__ import annotations

import json

RECORDS = """A JSON service over HTTP where each person signs up, signs in and keeps their own records.

## Requirements
- Sign up with a username and a password
- Sign in, which gives a token for the requests that follow
- Create a record with a title and a note
- List your own records
- Read one of your records
- Change the title or the note of one of your records
- Delete one of your records
- Accounts and records survive a restart
- One person's records are never visible to another
- Invalid input is refused without storing anything
- Passwords are never stored as given
- Every record request without a valid token is refused with 401

## Interface
- `POST /signup` answers 201, or 409 when the username is taken.
- `POST /signin` answers 200 with a token.
- `GET /records` answers 200 with the signed-in person's records."""

PAGE = """A page in the browser for the same records.

## Requirements
- The page at `/` shows a sign-up form and a sign-in form
- After signing in, the page lists the person's records
- The page has a form to add a record with a title and a note
- Each listed record can be opened to show its note
- Each listed record can be edited in place
- Each listed record can be removed
- The page shows a message when the list is empty
- The page shows the reason when a request is refused
- Signing out returns to the sign-in form
- The page works on a narrow phone screen
- The page keeps the person signed in after a reload
- The page never shows another person's records

## Interface
- The page is served at `/` and uses only the routes the records part names."""

BRIEF = f"# Records\n\n{RECORDS}\n\n{PAGE}\n"
FREEZES = "POST /signup, POST /signin and GET /records as the interface states them"


def reply(parts: list[dict[str, str]] | None = None) -> str:
    """A model's reply naming `parts`; by default the cut that holds: the records part, then the page over it."""
    if parts is None:
        parts = [{"title": "Records", "text": RECORDS, "freezes": FREEZES},
                 {"title": "Records page", "text": PAGE, "freezes": ""}]
    return "Here is the cut.\n```json\n" + json.dumps({"parts": parts}) + "\n```\n"


def answering(text: str):
    """A model call that answers `text` to any prompt."""
    return lambda prompt: text


def never_asked(prompt: str) -> str:
    """A model call standing for one that must not be made: answered, it would cut nothing."""
    raise AssertionError("the model was asked to cut the brief")
