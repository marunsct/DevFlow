"""Per probe runner, the modules the harness writes for checks of its own beyond the interface contract's lines.

A pack names its probe runner (`StackPack.probe_runner`), and `app.acceptance.interface_contract.PROBE_RUNNERS` says
what compiles the contract's lines into that runner's checks and the command that runs them. Two mechanisms write
modules of their own for the same runners: the brief's own examples run at release (`app.acceptance.brief_examples`)
and the request a review finding carries as its check (`app.graph.findings_on_a_check`). What each runner's module
holds is said here, once per runner, so those mechanisms ask by the runner's name and hold no runner's text.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable

# --- the brief's own examples -----------------------------------------------------------------------------------------

#: Per runner whose probe writes a file of its own, the name its brief-examples module takes inside the suite's own
#: folder (whose conftest gives `base_url`). A runner whose specs a configuration finds keeps the probe's own place.
BRIEF_EXAMPLES_FILES: dict[str, str] = {"pytest": "test_zz_harness_brief_examples.py"}

#: The Playwright spec, a script of its own as `packs/inert_parts.js` is: `%s` is the cases' JSON, then the JSON of
#: what a test says first when it could not make what its example needs.
_BRIEF_EXAMPLES_SPEC = (Path(__file__).parent / "packs" / "brief_examples_probe.js").read_text(encoding="utf-8")

_BRIEF_EXAMPLES_MODULE = r'''"""Written by the harness for the brief's own examples, then removed."""
import json
import urllib.error
import urllib.parse
import urllib.request

import pytest

CASES = json.loads(%r)
NOT_MADE = %r
TOKEN_KEYS = ("token", "access_token", "accessToken", "jwt", "id_token")


def holds(want, got):
    if want is None:
        return got is None
    if isinstance(want, bool) or isinstance(got, bool):
        return want is got
    if isinstance(want, dict):
        return isinstance(got, dict) and all(k in got and holds(v, got[k]) for k, v in want.items())
    if isinstance(want, list):
        if not isinstance(got, list):
            return False
        at = 0
        for item in want:
            while at < len(got) and not holds(item, got[at]):
                at += 1
            if at >= len(got):
                return False
            at += 1
        return True
    if isinstance(want, (int, float)):
        return isinstance(got, (int, float)) and abs(float(want) - float(got)) < 1e-9
    return want == got


def _call(base_url, method, path, body, token):
    data, headers = None, {}
    if body is not None:
        data = json.dumps(body).encode()
        headers["content-type"] = "application/json"
    if token:
        headers["authorization"] = "Bearer " + token
    request = urllib.request.Request(base_url.rstrip("/") + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as answer:
            return answer.status, answer.read()
    except urllib.error.HTTPError as answer:
        return answer.code, answer.read()


def _inner(body):
    return body if isinstance(body, dict) else {}


@pytest.mark.parametrize("case", CASES, ids=[case["title"] for case in CASES])
def test_brief_example(case, base_url):
    if case["kind"] != "http":
        pytest.skip(NOT_MADE + " a page: this runner sends HTTP requests only")
    made, token = None, None
    for n, r in enumerate(case["requests"], start=1):
        if "{id}" in r["path"] and made is None:
            pytest.skip(NOT_MADE + " no record was made before " + r["path"])
        path = r["path"].replace("{id}", urllib.parse.quote(str(made), safe=""))
        status, raw = _call(base_url, r["method"], path, r["body"], token)
        text = (raw or b"").decode("utf-8", "replace")
        try:
            body = json.loads(text)
        except ValueError:
            body = ValueError
        said = "request %%d %%s %%s answered %%d: %%s" %% (n, r["method"], path, status, " ".join(text[:300].split()))
        if r["status"] is not None:
            assert status == r["status"], said
        if r["json"] is not None:
            assert holds(r["json"], body), said + " - which does not hold " + json.dumps(r["json"])[:300]
        found = _inner(body).get("id", _inner(_inner(body).get("data")).get("id"))
        if found is not None and status < 300 and r["method"] in ("POST", "PUT"):
            made = found
        for key in TOKEN_KEYS:
            if isinstance(_inner(body).get(key), str):
                token = _inner(body)[key]
'''


def _brief_examples_module(cases: list[dict[str, Any]], not_made: str) -> str:
    return _BRIEF_EXAMPLES_MODULE % (json.dumps(cases), not_made)


def _brief_examples_spec(cases: list[dict[str, Any]], not_made: str) -> str:
    return _BRIEF_EXAMPLES_SPEC % (json.dumps(cases), json.dumps(not_made))


#: Per runner, its brief-examples module from the cases and the unchecked marker; a runner not named gets the spec.
_BRIEF_EXAMPLES: dict[str, Callable[[list[dict[str, Any]], str], str]] = {
    "pytest": _brief_examples_module, "playwright": _brief_examples_spec}


def brief_examples(runner: str, cases: list[dict[str, Any]], not_made: str) -> str:
    """The runner's module holding the request and page examples (`cases`), one test each, titled by their case's
    title; a test that cannot make what its example needs is skipped saying `not_made` first."""
    return _BRIEF_EXAMPLES.get(runner, _brief_examples_spec)(cases, not_made)


def placed_for_brief_examples(runner: str, probe: dict[str, Any], folder: str) -> dict[str, Any]:
    """`probe` writing its module into the suite's own `folder` under the brief-examples name, and running it there,
    when its runner writes a file of its own; as it was otherwise."""
    name = BRIEF_EXAMPLES_FILES.get(runner)
    if not probe.get("file") or not name:
        return probe
    file = f"{folder}/{name}"
    return {**probe, "file": file,
            "command": tuple(file if part == probe["file"] else part for part in probe["command"])}


# --- a review finding's request ---------------------------------------------------------------------------------------

_FINDING_CHECKS_TAIL = '''

FINDING_CHECKS = json.loads(%r)


@pytest.mark.parametrize("check", FINDING_CHECKS, ids=[check["id"] for check in FINDING_CHECKS])
def test_finding_check(check, base_url):
    extra = {} if check["unsigned"] else _signed_in(base_url)
    status, raw = _call(base_url, check["method"], check["path"], check["body"], extra)
    text = (raw or b"").decode("utf-8", "replace")
    said = " It said: " + " ".join(text[:300].split())
    if check["status"]:
        assert status == check["status"], f"Received: {status}." + said
    if check["output"]:
        assert check["output"] in text, f"Received: {status}." + said
'''


def _finding_checks_module(cases: list[dict[str, Any]], plan: dict[str, Any] | None = None) -> str:
    """A pytest module sending each request, held to its status and text; signed in as the contract probe signs in."""
    from app.acceptance import interface_contract as ic

    return ic._pytest_module([], plan) + _FINDING_CHECKS_TAIL % json.dumps(cases)  # noqa: SLF001 - its sign-in and call


def _finding_checks_spec(cases: list[dict[str, Any]], plan: dict[str, Any] | None = None) -> str:
    """A Playwright spec sending each request, held to its status and text; signed in as the contract probe signs in."""
    from app.acceptance import interface_contract as ic

    tests = []
    for case in cases:
        signed = "" if case["unsigned"] else "headers: await signedIn(request), "
        data = "" if case["body"] is None else f"data: {json.dumps(case['body'])}, "
        tests.append(
            f"test({json.dumps(case['id'])}, async ({{ request }}) => {{\n"
            f"  const answer = await request.fetch({json.dumps(case['path'])}, {{ method: {json.dumps(case['method'])}, "
            f"{data}{signed}failOnStatusCode: false }});\n"
            "  const text = await answer.text();\n"
            f"  const said = {json.dumps(ic.IT_SAID)} + text.slice(0, 300).replace(/\\s+/g, ' ');\n"
            + (f"  expect(answer.status(), said).toBe({case['status']});\n" if case["status"] else "")
            + (f"  expect(text, said).toContain({json.dumps(case['output'])});\n" if case["output"] else "")
            + "});\n"
        )
    source = "import { test, expect } from '@playwright/test';\n\n" + "\n".join(tests)
    if plan is None:
        return source.replace("headers: await signedIn(request), ", "")
    return ic._with_sign_in_js(source, plan)  # noqa: SLF001 - the contract probe's own sign-in


#: Per runner, its module of a finding's requests from their cases (each `id`, `method`, `path`, `body`, `status`,
#: `output`, `unsigned`) and the contract's sign-in plan.
_FINDING_CHECKS: dict[str, Callable[..., str]] = {"pytest": _finding_checks_module, "playwright": _finding_checks_spec}


def sends_finding_checks(runner: str) -> bool:
    """Whether a finding's request can be sent through `runner`."""
    return runner in _FINDING_CHECKS


def finding_checks(runner: str, cases: list[dict[str, Any]], plan: dict[str, Any] | None = None) -> str:
    """The runner's module sending each case's request, held to its status and text, one test each named by its id."""
    return _FINDING_CHECKS[runner](cases, plan)
