"""The page reader (plan WL.6): a page's own words a part at a time, robots.txt obeyed, and no private address reached.

It returns a page's own words without its menus and scripts, in parts that say which of how many, and renders a page
in a browser only when it answered 403 or builds its text with scripts.

It obeys a site's robots.txt for its generic user agent, as the MCP fetch server does. RFC 9309: a robots.txt that is
missing (4xx) allows everything; one that cannot be reached (5xx, or no answer) is read as disallowing everything. The
user agent names the reader, never who runs it.

The harness runs beside private services - the database, the model server, a cloud's metadata service - and a page
it is handed may point at one, or redirect to one. Every hop is resolved and checked before it is requested.
"""
from __future__ import annotations

import re

import pytest

from app.tools import page_reader

ADDRESSES = {"docs.example.org": ["93.184.215.14"], "mirror.example.net": ["2606:2800:220:1::1"],
             "internal.example.org": ["10.0.0.7"], "metadata.example.org": ["169.254.169.254"]}
NO_ROBOTS = (404, {}, b"")


def _resolve(host):
    return ADDRESSES.get(host, [host])


def _site(pages, sent=None, robots=NO_ROBOTS):
    """A web of `pages` (url -> response, or one response for every url); `robots` answers every robots.txt."""
    def fetch(url, address):
        (sent if sent is not None else []).append(url)
        if url.endswith("/robots.txt"):
            if isinstance(robots, Exception):
                raise robots
            return robots
        return pages[url] if isinstance(pages, dict) else pages
    return fetch


def _read(response, page=1, render=None):
    return page_reader.read("https://docs.example.org/guide", page, fetch=_site(response), resolve=_resolve,
                            render=render or (lambda url, resolve: None))


def _html(body):
    return 200, {"content-type": "text/html; charset=utf-8"}, body.encode()


# --- a page's main text, a part at a time ----------------------------------------------------------------------------

def test_the_main_text_leaves_out_menus_footers_and_scripts():
    answer = _read(_html("<html><head><style>p{}</style></head><body><nav><a>Home</a><a>Pricing</a></nav>"
                         "<main><h1>Caching</h1><p>Set the cache size with <code>max_entries</code>; entries past "
                         "it are dropped oldest first.</p></main>"
                         "<footer>Copyright</footer><script>track()</script></body></html>"))

    assert answer["text"] == "# Caching\n\nSet the cache size with `max_entries`; entries past it are dropped oldest first."
    assert (answer["page"], answer["pages"]) == (1, 1)


def test_a_long_page_comes_in_parts_that_say_which_of_how_many():
    paragraphs = "".join(f"<p>Paragraph {n}: " + "the cache keeps entries. " * 30 + "</p>" for n in range(30))

    first = _read(_html(f"<html><body>{paragraphs}</body></html>"))
    second = _read(_html(f"<html><body>{paragraphs}</body></html>"), page=2)

    assert first["pages"] == second["pages"] >= 3
    assert len(first["text"]) <= 8_000 and first["text"].startswith("Paragraph 0:")
    assert second["text"].startswith("Paragraph ") and second["text"] not in first["text"]
    assert f"Page 2 of {second['pages']}" in second["note"]


def test_a_script_only_shell_is_rendered_once_in_a_browser():
    rendered = []

    def render(url, resolve):
        rendered.append(url)
        return "Caching: set max_entries."

    answer = _read(_html("<html><body><div id='root'></div><script src='/app.js'></script></body></html>"),
                   render=render)

    assert answer["text"] == "Caching: set max_entries." and rendered == ["https://docs.example.org/guide"]


def test_a_403_page_is_tried_in_a_browser_and_refused_plainly_when_none_is_here():
    shown = _read((403, {"content-type": "text/html"}, b"<html><body>Checking your browser</body></html>"),
                  render=lambda url, resolve: "The guide, after the check.")
    refused = _read((403, {"content-type": "text/html"}, b"<html><body>Checking your browser</body></html>"))

    assert shown["text"] == "The guide, after the check."
    assert "403" in refused["error"] and "text" not in refused


def test_a_page_with_its_own_text_is_never_rendered():
    rendered = []

    _read(_html("<html><body><article><p>" + "Real text about caching. " * 20 + "</p></article>"
                "<script>analytics()</script></body></html>"),
          render=lambda url, resolve: rendered.append(url))

    assert rendered == []


def test_a_file_that_is_not_text_is_not_read():
    answer = _read((200, {"content-type": "application/pdf"}, b"%PDF-1.7"))

    assert "not a text page" in answer["error"]


# --- robots.txt ------------------------------------------------------------------------------------------------------

PAGE = (200, {"content-type": "text/plain"}, b"How to configure the cache.")


def _read_under(robots, sent):
    return page_reader.read("https://docs.example.org/guide/cache", fetch=_site(PAGE, sent, robots), resolve=_resolve)


@pytest.mark.parametrize("robots", [
    (200, {}, b"User-agent: *\nDisallow: /\n"),
    (200, {}, b"User-agent: *\nDisallow: /guide/\n"),
    (503, {}, b""),
    TimeoutError("robots.txt timed out"),
])
def test_a_page_robots_txt_disallows_or_cannot_answer_for_is_not_read(robots):
    sent = []

    answer = _read_under(robots, sent)

    assert "robots.txt" in answer["error"]
    assert sent == ["https://docs.example.org/robots.txt"], "the page itself is never requested"


@pytest.mark.parametrize("robots", [
    (200, {}, b"User-agent: *\nDisallow: /private/\n"),
    (404, {}, b""),
    (200, {}, b"User-agent: SomeOtherBot\nDisallow: /\n"),
])
def test_a_page_robots_txt_allows_is_read(robots):
    answer = _read_under(robots, [])

    assert answer["text"] == "How to configure the cache."


def test_the_user_agent_names_the_reader_and_no_one_s_details():
    assert re.fullmatch(r"[\w.-]+/[\d.]+", page_reader.USER_AGENT)
    assert "@" not in page_reader.USER_AGENT and "http" not in page_reader.USER_AGENT


# --- private addresses, even after a redirect ------------------------------------------------------------------------

@pytest.mark.parametrize("url", [
    "http://127.0.0.1:8000/admin", "http://10.1.2.3/", "http://169.254.169.254/latest/meta-data/",
    "http://[::1]/", "http://[::ffff:127.0.0.1]/", "http://224.0.0.1/", "http://0.0.0.0/",
    "https://internal.example.org/notes", "file:///etc/passwd", "https://user:secret@docs.example.org/",
])
def test_a_private_or_unreadable_address_is_refused_without_a_request(url):
    sent = []

    answer = page_reader.read(url, fetch=_site({}, sent), resolve=_resolve)

    assert "error" in answer and sent == []


def test_a_public_page_that_redirects_to_a_private_one_is_refused_at_the_hop():
    sent = []
    pages = {"https://docs.example.org/guide": (302, {"location": "https://metadata.example.org/latest"}, b"")}

    answer = page_reader.read("https://docs.example.org/guide", fetch=_site(pages, sent), resolve=_resolve)

    assert "not on the public internet" in answer["error"] and "metadata.example.org" in answer["error"]
    assert not [url for url in sent if "metadata" in url]


def test_a_redirect_to_a_public_page_is_followed():
    sent = []
    pages = {"https://docs.example.org/old": (301, {"location": "https://mirror.example.net/new"}, b""),
             "https://mirror.example.net/new": (200, {"content-type": "text/plain"}, b"The guide moved here.")}

    answer = page_reader.read("https://docs.example.org/old", fetch=_site(pages, sent), resolve=_resolve)

    assert answer["url"] == "https://mirror.example.net/new" and answer["text"] == "The guide moved here."


def test_more_than_five_redirects_are_not_followed():
    pages = {f"https://docs.example.org/{n}": (302, {"location": f"/{n + 1}"}, b"") for n in range(10)}

    answer = page_reader.read("https://docs.example.org/0", fetch=_site(pages, []), resolve=_resolve)

    assert "redirected more than 5 times" in answer["error"]
