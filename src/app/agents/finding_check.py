"""The check a gating review finding carries: what shows, now, that the product is wrong (plan item 3, arm C).

Behind `REVIEW_FINDINGS_JUDGED_BY_THEIR_CHECKS` (`app.graph.findings_on_a_check`; also on with the old name
`FINDINGS_CLOSE_ON_A_FAILING_CHECK`). Measured over a week of runs: 1,695
defects raised, 42% fixed, 55% left open, 167 fixes put back, 14% of fix-stage minutes ending in a fix; a sample of
findings showed rules the specification invented held as defects and repairs nobody could tell were done. A finding a
fixer cannot run is one nobody can close. So, with the switch on, the code and milestone reviewers answer each blocking
or major finding with one check the harness runs once against the product: a command, an HTTP request with the status
and text a correct product answers, or a test command naming the one test - and the sentence of the brief, of a numbered
acceptance criterion or of the interface it holds the product to, word for word.

The schemas below are the reviewers' own with one field more. They keep the class names of the schemas they extend,
so the answer tool the model calls is named as before; the base schemas, which the workflow stores, are unchanged and
never carry the check (`app.graph.findings_on_a_check` keeps it in the workspace).
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.agents import code_reviewer as _code_reviewer
from app.agents import milestone_reviewer as _milestone_reviewer


class FindingCheck(BaseModel):
    """One check that fails now on the product and passes once the finding is fixed."""

    model_config = ConfigDict(extra="ignore")

    kind: Literal["command", "http", "test"] = Field(
        ...,
        description=(
            "command: a program run in the project folder; http: one request to the running product; "
            "test: the project's test command naming the one test that shows it."
        ),
    )
    command: str = Field(
        default="",
        description="For command and test: the program and its arguments, as typed in the project folder.",
    )
    method: str = Field(default="", description="For http: GET, POST, PUT, PATCH or DELETE.")
    path: str = Field(default="", description="For http: the path, such as /items/1.")
    body: str = Field(default="", description="For http: the JSON body sent, or empty for none.")
    expect_status: int | None = Field(
        default=None, description="For http: the status a correct product answers."
    )
    expect_exit: int | None = Field(
        default=None, description="For command and test: the exit code a correct product gives (0 when left out)."
    )
    expect_output: str = Field(
        default="",
        description="Text a correct product's output or answer contains; empty when the status or exit code is enough.",
    )
    quote: str = Field(
        ...,
        description=(
            "The sentence of the brief, of a numbered acceptance criterion or of the interface contract this holds "
            "the product to, copied word for word."
        ),
    )

    @field_validator("method", mode="before")
    @classmethod
    def _upper(cls, value: Any) -> Any:
        return str(value or "").strip().upper()

    @field_validator("expect_status", "expect_exit", mode="before")
    @classmethod
    def _a_number(cls, value: Any) -> Any:
        """"404", "exit 1" or "" read as the number they hold, None when none."""
        if value is None or isinstance(value, int):
            return value
        digits = "".join(ch for ch in str(value) if ch.isdigit())
        return int(digits) if digits else None


#: What the reviewers are asked, with the switch on. No word of the banned list (the request reaches a model).
ASKED = (
    "Each blocking or major finding carries `check`: one way the harness can show, now, that the product is wrong, "
    "which a correct product passes. Use `kind` `http` with `method`, `path`, an optional JSON `body` and the "
    "`expect_status` (and any `expect_output` text) a correct product answers; `command` with the program and its "
    "arguments run in the project folder and the `expect_exit` (and any `expect_output`) a correct product gives; or "
    "`test` with the project's test command naming the one test that shows it. `quote` is the sentence of the brief, "
    "of a numbered acceptance criterion, or of the interface contract the finding holds the product to, copied word "
    "for word. The harness runs each check once before anything is fixed: a finding whose check passes or cannot run, "
    "or whose check fails but quotes none of these, is recorded as a note, not sent for a fix. A rule the brief does "
    "not state is not a finding."
)


class CodeReviewFinding(_code_reviewer.CodeReviewFinding):
    """`app.agents.code_reviewer.CodeReviewFinding` with its check."""

    check: FindingCheck | None = Field(
        default=None, description="For a blocking or major finding: the check that shows it fails now."
    )


class CodeReviewOutput(_code_reviewer.CodeReviewOutput):
    """`app.agents.code_reviewer.CodeReviewOutput` whose findings carry their checks."""

    findings: list[CodeReviewFinding] = Field(default_factory=list)


class MilestoneReviewFinding(_milestone_reviewer.MilestoneReviewFinding):
    """`app.agents.milestone_reviewer.MilestoneReviewFinding` with its check."""

    check: FindingCheck | None = Field(
        default=None, description="For a blocking or major finding: the check that shows it fails now."
    )


class MilestoneReviewOutput(_milestone_reviewer.MilestoneReviewOutput):
    """`app.agents.milestone_reviewer.MilestoneReviewOutput` whose findings carry their checks."""

    findings: list[MilestoneReviewFinding] = Field(default_factory=list)


def check_of(finding: Any) -> FindingCheck | None:
    """The check a finding carries; None when it carries none or one that does not read as a check."""
    raw = getattr(finding, "check", None)
    if raw is None:
        return None
    if isinstance(raw, FindingCheck):
        return raw
    try:
        return FindingCheck.model_validate(raw if isinstance(raw, dict) else raw.model_dump())
    except Exception:  # noqa: BLE001 - no check that reads is no check
        return None


def without_checks(review: Any, base: type[BaseModel]) -> Any:
    """`review` as the workflow's own schema `base`: every field but the findings' checks. Never raises."""
    if review is None or type(review) is base:
        return review
    try:
        return base.model_validate(review.model_dump(exclude={"findings": {"__all__": {"check"}}}))
    except Exception:  # noqa: BLE001 - the review as it came is still a review
        return review


def rendered(check: FindingCheck | dict[str, Any] | None) -> str:
    """One check as a person or a fixer reads it: what is run and what a correct product does."""
    if check is None:
        return ""
    if isinstance(check, dict):
        try:
            check = FindingCheck.model_validate(check)
        except Exception:  # noqa: BLE001
            return ""
    if check.kind == "http":
        sent = f" with body {check.body}" if check.body.strip() else ""
        wanted = [f"answers {check.expect_status}"] if check.expect_status else []
        if check.expect_output:
            wanted.append(f"its answer contains {check.expect_output!r}")
        return f"`{check.method or 'GET'} {check.path}`{sent}: a correct product " + " and ".join(wanted or ["answers"])
    wanted = [f"exits {check.expect_exit if check.expect_exit is not None else 0}"]
    if check.expect_output:
        wanted.append(f"prints {check.expect_output!r}")
    return f"`{check.command}`: a correct product " + " and ".join(wanted)


__all__ = ["ASKED", "CodeReviewFinding", "CodeReviewOutput", "FindingCheck", "MilestoneReviewFinding",
           "MilestoneReviewOutput", "check_of", "rendered", "without_checks"]
