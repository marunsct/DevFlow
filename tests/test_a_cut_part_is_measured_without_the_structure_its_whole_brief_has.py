"""A part of a cut brief is measured without the structure the whole brief has (LF.2446, plan 3.00 item 21).

Measured: with `MEDIUM_BRIEF_AS_CHAINED_PARTS` on, the cut was asked on both capability briefs and refused every time,
"part 1 is red by the fit check (a database server; a page with its own service and accounts)", so every chained-on
run was built whole. A part had to be green by the fit check, and the fit check calls a brief amber or red for what
the product is made of as well as for its size. Every part of a brief built in parts shares that structure - each is
built on the product before it - and the first part keeps the page and the accounts, so no cut could hold. Now a part
holds when it is green but for the structure the whole brief has too, with its size measured inside the green band.
A part too large, or with a structure the brief does not have, is still refused.
"""
from __future__ import annotations

import pytest

from app.graph import chained_parts, run_fit
from chained_briefs import FREEZES, PAGE, RECORDS, answering, reply

#: The records service and the page over it, each saying it is a page served by the service with accounts.
SERVED = RECORDS.replace("A JSON service over HTTP where", "A JSON service over HTTP, which also serves the page at `/`,"
                         " where")
PAGE_SERVED = PAGE.replace("A page in the browser for the same records.",
                           "A page in the browser for the same records, served by the same service.")
BRIEF = f"# Records\n\n{SERVED}\n\n{PAGE_SERVED}\n"


@pytest.fixture(autouse=True)
def a_measured_model(monkeypatch):
    """The configured model with a measured tier, as the fit check reads it at a run's start."""
    monkeypatch.setattr("app.stacks.support_matrix.the_model_and_its_tier", lambda: ("a-model", "standard"))


def _parts(first: str, second: str = PAGE_SERVED) -> list[dict[str, str]]:
    return [{"title": "Records", "text": first, "freezes": FREEZES},
            {"title": "Records page", "text": second, "freezes": ""}]


def test_each_part_is_past_green_only_for_the_page_with_its_service_and_accounts():
    """The premise: the brief is red, and each part is amber for the one structural reason the brief has too."""
    reasons = ["a page with its own service and accounts"]

    assert run_fit.at_the_start(BRIEF)["verdict"] == "red"
    assert [(fit["verdict"], fit["reasons"]) for fit in (run_fit.at_the_start(f"# Records\n\n{SERVED}"),
                                                          run_fit.at_the_start(f"# Page\n\n{PAGE_SERVED}"))] == [
        ("amber", reasons), ("amber", reasons)]


def test_a_cut_whose_parts_share_only_the_brief_s_structure_holds():
    cut = chained_parts.cut(BRIEF, answering(reply(_parts(SERVED))))

    assert cut.why_not == ""
    assert [part.title for part in cut.parts] == ["Records", "Records page"]


@pytest.mark.parametrize("first, why", [
    (f"{SERVED}\n\n{PAGE_SERVED}", "numbered acceptance criteria, past the 21"),
    (SERVED.replace("- Passwords are never stored as given",
                    "- Passwords are never stored as given\n- Records are kept in PostgreSQL"),
     "a database server (PostgreSQL)"),
], ids=["a part past green by its size", "a part with a structure the brief does not have"])
def test_a_part_past_green_for_more_than_the_brief_s_structure_is_still_refused(first, why):
    cut = chained_parts.cut(BRIEF, answering(reply(_parts(first))))

    assert cut.parts == ()
    assert cut.why_not.startswith("part 1 is ") and why in cut.why_not


def test_the_fit_check_tells_what_a_product_is_made_of_from_how_large_it_is():
    fit = run_fit.fit_of({"criteria": 25, "routes": 15, "interface": True, "database_server": "PostgreSQL",
                          "page_service_accounts": True, "stack": "supported"})

    assert fit["structural"] == ["a database server (PostgreSQL)", "a page with its own service and accounts"]
    assert {reason for reason in fit["reasons"] if reason not in fit["structural"]} == {
        "25 numbered acceptance criteria, past the 21 of the largest brief measured to deliver",
        "15 routes named, past the 12 of any brief measured"}
