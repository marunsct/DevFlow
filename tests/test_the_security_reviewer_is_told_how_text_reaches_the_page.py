"""The security reviewer gets the fact that settles a DOM-injection finding.

`how_the_page_receives_text` was built for the milestone reviewer, which
recorded a major XSS finding in one run against a product whose only text
write was `textSpan.textContent = task.text`, and the run was stopped after
three revisions over a defect that did not exist.

It went to that reviewer and no further. The security reviewer is the stage
whose job this is, and it made the same mistake with no way to check: one
run reported "renders task names using innerHTML without sanitization"
against a product that assigns `textContent` three times and `innerHTML` never.

Two stages can make this finding. The answer was computed for one of them.
"""

from __future__ import annotations

import pytest

from app.agents.security_reviewer import build_security_review_request


def _brief(root) -> str:
    built = build_security_review_request(["app.js"], "no tools", str(root))
    return built["messages"][0]["content"]


@pytest.mark.parametrize("code", [
    "const li = document.createElement('li');\nli.textContent = task.title;\nlist.innerHTML = '';\n",
    # `innerHTML = ""` parses nothing: calling it an injection route is the mistake this exists to prevent.
    "list.innerHTML = '';\nli.textContent = t;\n",
    # The run that prompted this, reduced to the three writes its `app.js` actually made.
    "list.textContent = '';\nspan.textContent = `${sanitizedTitle}${sanitizedDescription}`;\n"
    "deleteBtn.textContent = 'Delete';\n",
], ids=["text writes and a cleared list", "clearing a container", "the measured run"])
def test_a_product_that_only_writes_text_says_a_dom_injection_finding_would_be_incorrect(tmp_path, code):
    (tmp_path / "app.js").write_text(code)
    brief = _brief(tmp_path)
    assert "only through `textContent`" in brief
    assert "An injection finding about DOM insertion would be incorrect" in brief


def test_a_product_that_assigns_markup_says_that_instead(tmp_path):
    (tmp_path / "app.js").write_text("list.innerHTML = `<li>${task.title}</li>`;\n")
    brief = _brief(tmp_path)
    assert "assign markup" in brief
    assert "worth checking" in brief


def test_a_product_with_no_dom_writes_adds_nothing(tmp_path):
    (tmp_path / "app.js").write_text("export function addTask(t) { return t; }\n")
    brief = _brief(tmp_path)
    assert "How this product writes to the page" not in brief
    # and the rest of the brief is still intact
    assert "Tool permissions context" in brief
