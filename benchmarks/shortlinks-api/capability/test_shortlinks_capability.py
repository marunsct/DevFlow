"""Capability tests for shortlinks-api (combined plan 2026-12-22, item 6), written from brief.md's Interface alone.

Each test holds one rule the brief states in one sentence that the hidden and quality sets do not check; it quotes
that sentence. The service is started by `conftest.py` (the hidden set's file unchanged). Proven both ways by
`scripts/bench/check_added_tests.py shortlinks-api` (`capability-breaks.json`).
"""

import re
import uuid

import httpx


def _make(api, url="https://example.com/a/long/path", code=None):
    body = {"url": url} if code is None else {"url": url, "code": code}
    return api.post("/links", json=body)


def _code() -> str:
    return f"k{uuid.uuid4().hex[:7]}"


def test_every_code_made_is_six_letters_and_digits_and_its_own(api):
    """The hidden test reads one code; a code maker that draws from a wider alphabet (`-` and `_`, say) is seen only
    across many.

    Brief: "`POST /links` with `{"url": ...}` creates a link with a code of 6 letters and digits, and answers 201
    with the link."
    """
    codes = []
    for n in range(60):
        answer = _make(api, url=f"https://example.com/many/{n}")
        assert answer.status_code == 201, answer.text
        codes.append(answer.json()["code"])
    assert [c for c in codes if not re.fullmatch(r"[A-Za-z0-9]{6}", c)] == []
    assert len(set(codes)) == len(codes)


def test_a_code_already_taken_is_refused_and_keeps_its_own_address(api):
    """A store that writes over a taken code (an insert-or-replace) still answers 409 and loses the first link.

    Brief: "With `{"url": ..., "code": ...}` it uses that code; a code already taken is refused with 409."
    """
    code = _code()
    first = _make(api, url="https://example.com/first", code=code)
    assert first.status_code == 201 and first.json()["code"] == code
    api.get(f"/r/{code}", follow_redirects=False)
    assert _make(api, url="https://example.com/second", code=code).status_code == 409
    kept = api.get(f"/links/{code}").json()
    assert kept["url"] == "https://example.com/first" and kept["visits"] == 1, kept
    follow = api.get(f"/r/{code}", follow_redirects=False)
    assert follow.headers.get("location") == "https://example.com/first"


def test_an_address_that_is_not_web_is_refused_whatever_its_type_and_its_code_stays_free(api):
    """A missing, null or numeric `url` does not start with `http://` either; and a refused link takes no code.

    Brief: "A `url` that does not start with `http://` or `https://` is refused with 400 or 422, and nothing is stored."
    """
    before = len(api.get("/links").json())
    code = _code()
    for body in ({"url": "ftp://example.com/f", "code": code}, {"url": None}, {"url": 42}, {"code": _code()},
                 {"url": ["https://example.com"]}):
        answer = api.post("/links", json=body)
        assert answer.status_code in (400, 422), f"{body} answered {answer.status_code}"
    assert len(api.get("/links").json()) == before
    assert api.get(f"/links/{code}").status_code == 404
    assert _make(api, url="https://example.com/now", code=code).status_code == 201


def test_only_following_a_code_counts_a_visit(api):
    """Reading a link, or the list, is not a visit; each follow is exactly one.

    Brief: "`GET /r/{code}` answers 302 with the link's address in the `Location` header and counts one visit, or 404."
    """
    code = _make(api, url="https://example.com/count").json()["code"]
    for _ in range(3):
        api.get(f"/links/{code}")
        api.get("/links")
    assert api.get(f"/links/{code}").json()["visits"] == 0
    for _ in range(3):
        api.get(f"/r/{code}", follow_redirects=False)
        api.get(f"/links/{code}")
    assert api.get(f"/links/{code}").json()["visits"] == 3


def test_the_location_is_the_address_exactly_as_given(api):
    """Query strings, escapes and fragments are part of the address; nothing is re-encoded or dropped.

    Brief: "`GET /r/{code}` answers 302 with the link's address in the `Location` header and counts one visit, or 404."
    """
    for url in ("https://example.com/search?q=short+links&page=2&sort=a%20b#results",
                "http://example.org:8080/Path/With/CAPS/?x=1;y=2",
                "https://example.net/%E6%97%A5%E6%9C%AC/~user/file.tar.gz"):
        code = _make(api, url=url).json()["code"]
        answer = api.get(f"/r/{code}", follow_redirects=False)
        assert answer.status_code == 302 and answer.headers["location"] == url, answer.headers.get("location")
        assert api.get(f"/links/{code}").json()["url"] == url


def test_the_list_holds_each_link_whole_with_its_visits(api):
    """The hidden test reads only the codes from the list; each entry is the whole link, visits as they are now.

    Brief: "A link is `{"code": <string>, "url": <string>, "visits": <integer>}`."
    """
    code = _make(api, url="https://example.com/listed").json()["code"]
    for _ in range(2):
        api.get(f"/r/{code}", follow_redirects=False)
    listed = api.get("/links")
    assert listed.status_code == 200
    entry = next(link for link in listed.json() if link.get("code") == code)
    assert entry.get("url") == "https://example.com/listed" and entry.get("visits") == 2, entry
    assert all(isinstance(link["visits"], int) and not isinstance(link["visits"], bool) for link in listed.json())


def test_a_delete_and_later_visits_last_across_a_restart(service, api):
    """The hidden restart test keeps one visit; a deleted link must stay deleted, and visits go on counting from what
    was kept.

    Brief: "Links and their visit counts persist across restarts"
    """
    kept = _make(api, url="https://example.net/kept").json()["code"]
    gone = _make(api, url="https://example.net/gone").json()["code"]
    api.get(f"/r/{kept}", follow_redirects=False)
    assert api.delete(f"/links/{gone}").status_code == 204
    service.restart()
    with httpx.Client(base_url=service.url, timeout=10) as fresh:
        assert fresh.get(f"/links/{gone}").status_code == 404
        assert fresh.get(f"/r/{gone}", follow_redirects=False).status_code == 404
        fresh.get(f"/r/{kept}", follow_redirects=False)
        assert fresh.get(f"/links/{kept}").json()["visits"] == 2
    service.restart()
    with httpx.Client(base_url=service.url, timeout=10) as fresh:
        assert fresh.get(f"/links/{kept}").json()["visits"] == 2
        assert gone not in {link["code"] for link in fresh.get("/links").json()}
