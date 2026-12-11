"""A README's start line followed by a comment that holds a URL is still its start line."""
from __future__ import annotations

from app.acceptance import stranger_replay

README = """# App

## Running

Serve the directory with any static server, e.g.:

```sh
node server.js        # serves on http://localhost:3000 (or $PORT)
```

then open it in a browser.
"""


def test_a_url_in_the_comment_after_the_command_does_not_make_it_not_a_command():
    assert stranger_replay.the_start_lines(README) == ["node server.js"]


def test_a_hash_inside_quotes_is_not_a_comment():
    readme = README.replace("node server.js        # serves on http://localhost:3000 (or $PORT)",
                            'node server.js --title "a # b"   # serves on http://localhost:3000')
    assert stranger_replay.the_start_lines(readme) == ['node server.js --title "a # b"']


def test_a_request_line_is_still_not_a_start():
    readme = README.replace("node server.js        # serves on http://localhost:3000 (or $PORT)",
                            "curl http://localhost:3000/items")
    assert stranger_replay.the_start_lines(readme) == []
