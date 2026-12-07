"""A gating finding about the server a test runner starts does not send a sprint back.

The pipeline asks for that server: a page is tested in a browser, the browser
needs it served, and the runner's configuration starts something to serve it.
One run's fix stage wrote `serve.js` because the browser suite had nothing to
start; the security review found, correctly, a path traversal in it, and the
milestone review made that blocking on the last revision allowed - for a brief
that is a static page with no server.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from app.graph.workflow import _findings_about_a_server_only_the_tests_start

TRAVERSAL = (
    "The static file server in `serve.js` resolves request paths directly using "
    "`resolve(ROOT, '.' + reqPath)` without sanitizing for path traversal."
)


class _Model(SimpleNamespace):
    """A finding or a review, as the review's model hands them over."""

    def model_copy(self, update):
        return _Model(**{**self.__dict__, **update})


def _project(root: Path, config_command: str) -> None:
    project = root / "app"
    project.mkdir()
    (project / "package.json").write_text('{"name": "app", "type": "module"}', encoding="utf-8")
    (project / "index.html").write_text("<html><body></body></html>\n", encoding="utf-8")
    (project / "serve.js").write_text("import { createServer } from 'http';\ncreateServer(() => {}).listen(3000);\n", encoding="utf-8")
    (project / "playwright.config.js").write_text(
        f"export default {{ webServer: {{ command: '{config_command}', port: 3000 }} }};\n",
        encoding="utf-8",
    )


def _after(root: Path, *descriptions: str, severity: str = "blocking"):
    review = _Model(findings=[_Model(severity=severity, description=d) for d in descriptions])
    return _findings_about_a_server_only_the_tests_start(review, str(root))


def test_the_finding_is_kept_and_stops_gating(tmp_path: Path) -> None:
    _project(tmp_path, "node serve.js")

    after = _after(tmp_path, TRAVERSAL, "Deleting a task does nothing.")

    assert [finding.severity for finding in after.findings] == ["minor", "blocking"]
    assert "started by the test runner's own configuration" in after.findings[0].description
    assert TRAVERSAL in after.findings[0].description


@pytest.mark.parametrize("command, finding", [
    ("npx http-server . -p 3000", TRAVERSAL),
    ("node serve.js", "`serve.js` and `index.html` both expose user input without escaping it."),
    ("node serve.js", "The server does not validate its input."),
], ids=["a-server-nothing-in-the-tests-starts", "a-finding-that-also-names-a-product-file", "a-finding-naming-no-file"])
def test_a_finding_about_the_product_s_own_server_still_gates(tmp_path: Path, command: str, finding: str) -> None:
    _project(tmp_path, command)

    after = _after(tmp_path, finding)

    assert [finding.severity for finding in after.findings] == ["blocking"]
