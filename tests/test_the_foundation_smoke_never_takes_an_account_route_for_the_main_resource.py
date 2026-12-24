"""The foundation smoke's create is a record of the product's own, never an account route (LF.2376).

Measured on a medium run: the contract listed `POST /auth/refresh -> 200` ahead of the first create of the product's
own records. The smoke took the refresh as "one record of the main resource is made", sent it the sign-in's token,
was answered 401, and raised one blocking defect that held every other fixer back until the run stopped. A route that
renews, ends or changes an account's session or secret is no record of the product's; the create the smoke asks is one
of the product's own records, the one it can read back when there is one.
"""
from __future__ import annotations

import pytest

from app.acceptance import foundation_smoke as smoke
from app.acceptance import interface_contract as ic

BODIES = [{"email": "ana@example.com", "password": "x"}, {"name": "mug", "sku": "MUG-01"}]


@pytest.mark.parametrize("route", ["/auth/refresh", "/api/auth/token/refresh", "/auth/logout", "/api/sign-out",
                                   "/auth/password/reset", "/api/auth/verify"])
def test_an_account_route_ahead_of_the_products_create_is_not_the_main_resource(route):
    lines = ic.parse(["AC-1 POST /auth/register -> 201", "AC-1 POST /auth/login -> 200",
                      f"AC-1 POST {route} -> 200", "AC-2 POST /products -> 201", "AC-2 GET /products -> 200",
                      "AC-2 GET /products/{id} -> 200, 404"])[0]

    plan, _ = smoke.the_smoke(lines, BODIES)

    assert plan["create"]["path"] == "/products"
    assert plan["create"]["read"] == "/products/{id}"


def test_a_create_that_is_read_back_is_taken_before_one_that_is_not():
    lines = ic.parse(["AC-1 POST /api/imports -> 202", "AC-2 POST /api/notes -> 201", "AC-2 GET /api/notes -> 200"])[0]

    plan, _ = smoke.the_smoke(lines, BODIES)

    assert plan["create"]["path"] == "/api/notes" and plan["create"]["list"] == "/api/notes"


def test_a_contract_whose_only_create_is_not_read_back_still_makes_it():
    lines = ic.parse(["AC-1 POST /api/imports -> 202", "AC-1 GET /api/status -> 200"])[0]

    plan, _ = smoke.the_smoke(lines, BODIES)

    assert plan["create"]["path"] == "/api/imports"


def test_a_contract_with_only_account_routes_makes_no_record():
    lines = ic.parse(["AC-1 POST /auth/register -> 201", "AC-1 POST /auth/login -> 200",
                      "AC-1 POST /auth/refresh -> 200", "AC-1 POST /auth/logout -> 204"])[0]

    plan, _ = smoke.the_smoke(lines, BODIES)

    assert plan["create"] is None and plan["sign_in"]["signin"] == "/auth/login"
