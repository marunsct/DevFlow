"""An answer leaves the connection it was sent on as it says: whole, nothing after it, and open unless it says closed.

Measured: a service answered a delete with 204, `Content-Length: 0` and a body of `{}`. Its server sent the 204,
refused the two bytes and closed the connection with no `Connection: close` in the answer, so the next request of any
client that keeps its connection open failed with "connection reset by peer". The locked suite opened a connection per
request and passed whole; a hidden test and a quality test were lost. The other probes cannot settle it either: one
runner's client opens a connection per request, the other's keeps them and does not ask again, and whether its next
request fails was seen to turn on whether the close reached it before or two milliseconds after that request.

So each route of the locked contract is asked over a socket of the probe's own, on a record made first where it takes
one, and the answer is read by what it declares. A finding, when the same request does it twice:

- `closed`: the answer was whole and did not say `Connection: close`, and the server closed the connection at once;
- `extra`: bytes came after the answer's end - a body on a 204 or 304, or one longer than its declared length - which
  the client reads as the start of its next answer;
- `short`: the body ended before its declared length, or before its last chunk.

Nothing is said of an answer that says `Connection: close`, of HTTP/1.0, of a 5xx and of a request nothing answered
(other probes' findings), nor of a connection closed once it has been idle for longer than the probe watches it. A
quality check, so on with no switch: asked at a green round (`workflow`) and at release (`probes_at_release`); its
coverage is in `.harness/contract-probe.json` as `kept_connection`.
"""
from __future__ import annotations

import json
import logging
import re
from functools import partial
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

#: How the defect's description begins; `still_raised`, the release and the round read it back.
CONNECTION_BROKEN = "An answer breaks the connection it was sent on:"

#: What a failed test of the probe throws before its finding, as JSON.
MARKER = "KEPT CONNECTION:"

#: Routes asked at most, so the probe stays a seconds-long step.
MOST_CASES = 24

#: The order routes are asked in, so the cap drops reads first: an answer with no body is most often a delete's.
_FIRST = ("DELETE", "POST", "PUT", "PATCH", "GET")

#: Why a test was skipped, as the coverage records it.
NOTHING_ANSWERED = "nothing answered the request"
NOT_PLAIN_HTTP = "the product's address is not plain HTTP"

_CASE_NUMBER = re.compile(r"\bkept connection (\d+):")


def kept_connection_cases(lines: list[Any], bodies: list[Any]) -> tuple[list[dict[str, Any]], list[Any]]:
    """(the requests the probe sends, the contract line each asks): each route of the contract once, sign-in aside."""
    from app.acceptance import edge_probe
    from app.acceptance import interface_contract as ic

    lines = [ic._a_literal_id_as_a_parameter(c) for c in lines if getattr(c, "kind", "") == "http"]  # noqa: SLF001
    # A body carrying a secret is a sign-in's, sent by the sign-in plan.
    examples = [b for b in bodies or [] if isinstance(b, dict) and b and not any(k in b for k in ic._SECRETS)]  # noqa: SLF001
    routes: dict[tuple[str, str], Any] = {}
    for check in lines:
        # Signing out would end the session the other requests are sent in.
        if check.method in _FIRST and not ic._SIGNS_IN.search(check.path) and not ic._SIGNS_UP.search(check.path):  # noqa: SLF001
            routes.setdefault((check.method, check.path), check)
    creates = {path.rstrip("/") for method, path in routes if method == "POST" and not ic._A_TEMPLATE.search(path)}  # noqa: SLF001
    asked = sorted(routes.values(), key=lambda c: _FIRST.index(c.method))[:MOST_CASES]
    cases = []
    for number, check in enumerate(asked, start=1):
        one = edge_probe._one_parameter(check.path)  # noqa: SLF001 - one reading of a route's parameter
        made = one is not None and one[0].rstrip("/") in creates
        cases.append({
            "id": f"kept connection {number}: {check.method} {check.path}", "method": check.method, "shown": check.path,
            # A route no record can be made for is asked for one that does not exist: its refusal is an answer too.
            "path": ic._A_PARAMETER_NAMED.sub(ic.A_RECORD_THAT_DOES_NOT_EXIST, check.path),  # noqa: SLF001
            "made_through": one[0].rstrip("/") if made else "", "before": one[0] if made else "",
            "after": one[1] if made else "", "parameter": one[2] if made else "id",
            "has_body": check.method in ("POST", "PUT", "PATCH"), "bodies": [*examples, {}],
        })
    return cases, asked


def _skipped() -> dict[str, str]:
    from app.acceptance import interface_contract as ic

    return {"made": ic.MADE_NO_RECORD, "unanswered": NOTHING_ANSWERED, "address": NOT_PLAIN_HTTP}


def checks_for(runner: str, cases: list[dict[str, Any]], plan: dict[str, Any] | None = None) -> str:
    """The module `runner` runs for `cases`, signed in as the contract's other probes are."""
    from app.stacks import probe_modules

    return probe_modules.kept_connection_checks(runner, cases, plan, MARKER, _skipped())


def what_the_test_found(test: Any) -> dict[str, Any] | None:
    """The finding a failed test of the probe threw after `MARKER`, or None when it threw none."""
    text = str(getattr(test, "message", "") or "")
    at = text.find(MARKER)
    if at < 0:
        return None
    try:
        found, _ = json.JSONDecoder().raw_decode(text[at + len(MARKER):].lstrip())
    except ValueError:
        return None
    return found if isinstance(found, dict) and found.get("kind") else None


def the_number_of(test: Any) -> int | None:
    """Which case a report's test is, from 0, by `kept connection N:` in its title; None when it names none."""
    number = _CASE_NUMBER.search(str(getattr(test, "name", "") or ""))
    return int(number.group(1)) - 1 if number else None


def kept_connection_errors(repo_root: str | Path, *,
                           runner: Any = None) -> list[tuple[dict[str, Any], dict[str, Any]]] | None:
    """Each request whose answer broke its connection, with what it did; None when the probe cannot run. Never raises."""
    try:
        from app.acceptance import interface_contract as ic
        from app.acceptance import probe_coverage, suite
        from app.stacks import contract, probe_modules

        root = Path(repo_root)
        lines = ic.the_locked_contract(root)[:ic.MOST_CHECKS]
        bodies = ic.bodies_for_the_probes(root)
        cases, asked = kept_connection_cases(lines, bodies)
        found = contract.the_pack(root)
        name = found[0].probe_runner if found else ""
        probe = ic.PROBE_RUNNERS.get(name)
        if not cases or probe is None or not probe_modules.asks_on_a_kept_connection(name):
            if cases:
                probe_coverage.write(root, "kept_connection", probe_coverage.coverage(
                    considered=len(asked), asked=[],
                    not_asked=[(c.line, "no runner on this stack probes it") for c in asked]))
            return None
        project_name = str((found[1] or {}).get("project") or "")
        run = runner or suite._sandbox_runner(root)  # noqa: SLF001 - the suite's own runner
        compiled = {**probe, "kept_connection_checks": partial(checks_for, name, plan=ic.sign_in_plan(lines, bodies))}
        report = ic._the_probe_s_report(root / project_name, project_name, compiled, cases, run,  # noqa: SLF001
                                        "kept_connection_checks")
        report = report if report is not None and report.found else None

        def check_of(test: Any) -> Any:
            at = the_number_of(test)
            return asked[at] if at is not None and at < len(asked) else None

        probe_coverage.write(root, "kept_connection", probe_coverage.coverage(
            considered=len(asked), asked=asked, report=report, check_of=check_of))
        if report is None:
            return None
        errors = [(cases[the_number_of(test)], finding) for test in report.tests
                  if check_of(test) is not None and getattr(test, "outcome", "") == "failed"
                  and (finding := what_the_test_found(test)) is not None]
        _with_what_the_server_printed(errors, ic.what_the_server_printed(root / project_name))
        return errors
    except Exception:  # noqa: BLE001 - a check that cannot run says nothing
        logger.debug("Could not probe what the contract's answers do to their connection", exc_info=True)
        return None


def _with_what_the_server_printed(errors: list[tuple[dict[str, Any], dict[str, Any]]], printed: str) -> None:
    """Gives each finding the error the server printed for its request: a server that breaks an answer off says why
    only in its own output. When none can be tied to its request, the first is given the last errors printed at all."""
    from app.acceptance import what_went_wrong
    from app.tools.untrusted_text import defanged

    if not printed or not errors:
        return
    for case, found in errors:
        if said := what_went_wrong.what_the_server_printed_for(printed, str(found.get("path") or ""), case["method"]):
            found["printed"] = defanged(said, what_went_wrong.MOST_PRINTED)
    if not any(found.get("printed") for _, found in errors):
        if said := what_went_wrong.what_the_server_printed(printed):
            errors[0][1]["printed_while"] = defanged(said, what_went_wrong.MOST_PRINTED)


def _the_request(case: dict[str, Any]) -> str:
    """`DELETE /notes/{id}` - as the defect names it, and as `still_raised` reads it back."""
    return f"`{case['method']} {case['shown']}`"


def what_it_did(found: dict[str, Any]) -> str:
    """What one answer did to its connection, in words."""
    from app.acceptance import what_went_wrong
    from app.tools.untrusted_text import defanged

    status, declared, kind = found.get("status"), found.get("declared"), found.get("kind")
    length = "" if declared is None else f" with `Content-Length: {declared}`"
    if kind == "extra":
        sent = f"{found.get('extra')} more bytes ({json.dumps(defanged(str(found.get('said') or ''), 80))})"
        said = (f"answered {status}{length}, an answer that has no body, and then sent {sent}" if status in (204, 304)
                else f"answered {status}{length} and then sent {sent} past the answer's end")
    elif kind == "short":
        end = "closed the connection" if found.get("ended", True) else "sent no more"
        said = (f"answered {status} in chunks and {end} before the last one" if found.get("got") is None
                else f"answered {status}{length}, sent {found.get('got')} bytes of it and {end}")
    else:
        said = (f"answered {status}{length}, and the server then closed the connection without saying so (the answer "
                "has no `Connection: close`)")
    if found.get("printed"):
        said += f" ({what_went_wrong.THE_SERVER_PRINTED} {found['printed']})"
    elif found.get("printed_while"):
        said += f" (while the probe ran, {what_went_wrong.THE_SERVER_PRINTED} {found['printed_while']})"
    return said


#: What breaks a connection, and what an answer does instead: the same for every finding of the probe.
THE_CAUSE = (
    "A client that keeps its connection open - as browsers, connection pools and most HTTP libraries do - then fails on "
    "its next request, whichever that is (`connection reset`, or an answer it cannot read); a test that opens a "
    "connection per request passes. The usual cause is a body, or a wrong `Content-Length`, on an answer that must "
    "have none: a handler that answers 204 or 304 and still hands back a value, where an empty object, an empty "
    "string in quotes and `null` are bodies too, or a length set by hand that is not the body's. The server sends the "
    "status, then refuses the bytes that do not fit and drops the connection, with the error in its own output only. "
    "Send a 204 or a 304 with no body at all, and let the server work out every other answer's length from the body "
    "it sends."
)


def kept_connection_description(found: list[tuple[dict[str, Any], dict[str, Any]]]) -> str:
    """The defect's description: each request, what its answer did, what that breaks and what usually causes it."""
    each = "; ".join(f"{_the_request(case)} {what_it_did(f)}" for case, f in found[:6])
    # Each request is named, so the probe asked again can tell whether any of them still does it.
    more = f"; the same of {', '.join(_the_request(case) for case, _ in found[6:])}" if len(found) > 6 else ""
    return f"{CONNECTION_BROKEN} {each}{more}. {THE_CAUSE}"


def still_raised(repo_root: str | Path, description: str, *, runner: Any = None) -> bool | None:
    """Whether a defect with this description would be raised again now; None when it is not this probe's or it cannot run."""
    text = str(description or "")
    if not text.startswith(CONNECTION_BROKEN):
        return None
    errors = kept_connection_errors(repo_root, runner=runner)
    if errors is None:
        return None
    return any(_the_request(case) in text for case, _ in errors)


def a_defect(found: list[tuple[dict[str, Any], dict[str, Any]]], owner: str) -> Any:
    """The defect a green round raises for what the probe found."""
    from app.agents.specialists import ReportedDefect
    from app.sprint import cause

    return ReportedDefect(
        description=kept_connection_description(found),
        severity="major",
        reproduction_steps="; ".join(
            f"on one connection kept open, send {_the_request(case)}"
            + (f" for a record made through `POST {case['made_through']}`" if case.get("made_through") else "")
            + ", then any other request" for case, _ in found[:6]),
        expected_behavior=("the answer is as long as it declares, a 204 or 304 has no body, and the next request on the "
                           "same connection is answered"),
        actual_behavior="; ".join(f"{_the_request(case)} {what_it_did(f)}" for case, f in found[:6]),
        affected_files=[],
        owner=owner,
        kind=cause.PROBE_FINDING,
        evidence=[cause.a_probe_request("kept connection", f"{case['method']} {case['shown']}")
                  for case, _ in found][:cause.MOST_EVIDENCE],
    )


__all__ = [
    "CONNECTION_BROKEN", "MARKER", "THE_CAUSE", "a_defect", "checks_for", "kept_connection_cases",
    "kept_connection_description", "kept_connection_errors", "still_raised", "the_number_of", "what_it_did",
    "what_the_test_found",
]
