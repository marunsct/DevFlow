"""Hidden acceptance tests for the medium-2 benchmark (a shop's stock and orders), written from brief.md only."""

import uuid

from conftest import log_in, make_product, place_order, product, register, sign_up_and_in


def _ids(response):
    assert response.status_code == 200, response.text
    return [item["id"] for item in response.json()]


def test_registers_with_a_role_and_refuses_a_taken_name_or_another_role(api):
    """Brief: "`POST /auth/register` with `{"username", "password", "role"}` answers 201 with `{"username", "role"}`,
    409 when the username is taken, or 400/422 when a field is missing or the role is neither `manager` nor
    `clerk`."""
    for role in ("manager", "clerk"):
        name = f"user{uuid.uuid4().hex[:8]}"
        made = api.post("/auth/register", json={"username": name, "password": "pw-one-123", "role": role})
        assert made.status_code == 201 and made.json()["username"] == name and made.json()["role"] == role
    taken = api.post("/auth/register", json={"username": name, "password": "pw-two-123", "role": "clerk"})
    assert taken.status_code == 409
    other = f"user{uuid.uuid4().hex[:8]}"
    for body in ({"username": other, "password": "pw-one-123", "role": "owner"},
                 {"username": other, "password": "pw-one-123"}, {"username": other, "role": "clerk"}):
        assert api.post("/auth/register", json=body).status_code in (400, 422), body


def test_logs_in_and_refreshes_the_access_token(api):
    """Brief: "`POST /auth/login` answers 200 with `{"access_token", "refresh_token"}`, or 401 when they do not match
    an account. `POST /auth/refresh` with `{"refresh_token"}` answers 200 with a new `access_token`, or 401."""
    name = register(api, "clerk", password="right-pass-1")
    assert api.post("/auth/login", json={"username": name, "password": "wrong-pass"}).status_code == 401
    tokens = log_in(api, name, "right-pass-1")
    refreshed = api.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 200, refreshed.text
    assert api.get("/products", headers={"Authorization": f"Bearer {refreshed.json()['access_token']}"}).status_code == 200
    assert api.post("/auth/refresh", json={"refresh_token": "not-a-refresh-token"}).status_code == 401


def test_requests_need_a_valid_token(api):
    """Brief: "Every other request but `/`, `/health` and `/openapi.json` sends `Authorization: Bearer
    <access_token>`; without a valid one it answers 401."
    """
    for path in ("/products", "/orders", "/reports/summary"):
        assert api.get(path).status_code == 401
        assert api.get(path, headers={"Authorization": "Bearer not-a-token"}).status_code == 401
    assert api.post("/orders", json={"customer": "x", "lines": []}).status_code == 401
    assert api.get("/health").status_code == 200


def test_a_manager_adds_a_product(api):
    """Brief: "A product is `{"id": <integer>, "sku", "name", "category", "price_cents", "stock", "reorder_level"}`.
    `POST /products` answers 201 with it"."""
    _, manager = sign_up_and_in(api, "manager")
    sku = f"TEA-{uuid.uuid4().hex[:6]}"
    made = make_product(api, manager, sku=sku, name="Green tea", category="drinks", price_cents=499, stock=12,
                        reorder_level=3)
    assert isinstance(made["id"], int)
    expected = {"sku": sku, "name": "Green tea", "category": "drinks", "price_cents": 499, "stock": 12,
                "reorder_level": 3}
    assert {key: made[key] for key in expected} == expected
    assert {key: product(api, manager, made["id"])[key] for key in expected} == expected


def test_a_used_sku_and_impossible_numbers_are_refused(api):
    """Brief: "A SKU already in use answers 409; a price below 1 or a negative stock or reorder level, 400 or 422."
    """
    _, manager = sign_up_and_in(api, "manager")
    first = make_product(api, manager)
    again = api.post("/products", json={**{k: first[k] for k in first if k != "id"}, "name": "copy"}, headers=manager)
    assert again.status_code == 409
    sku = f"BAD-{uuid.uuid4().hex[:6]}"
    base = {"sku": sku, "name": "bad", "category": "general", "price_cents": 100, "stock": 1, "reorder_level": 0}
    for wrong in ({"price_cents": 0}, {"price_cents": -5}, {"stock": -1}, {"reorder_level": -1}):
        assert api.post("/products", json={**base, **wrong}, headers=manager).status_code in (400, 422), wrong
    assert api.get("/products", params={"q": sku}, headers=manager).json() == []
    assert [p["name"] for p in api.get("/products", params={"q": first["sku"]}, headers=manager).json()] == [first["name"]]


def test_a_clerk_cannot_change_the_catalogue(api):
    """Brief: "Only a manager may create or change a product or restock it; a clerk gets 403 and nothing changes."
    """
    _, manager = sign_up_and_in(api, "manager")
    _, clerk = sign_up_and_in(api, "clerk")
    item = make_product(api, manager, price_cents=300, stock=4)
    sku = f"CLK-{uuid.uuid4().hex[:6]}"
    made = api.post("/products", json={"sku": sku, "name": "n", "category": "c", "price_cents": 1, "stock": 1,
                                       "reorder_level": 0}, headers=clerk)
    assert made.status_code == 403
    assert api.patch(f"/products/{item['id']}", json={"price_cents": 1}, headers=clerk).status_code == 403
    assert api.post(f"/products/{item['id']}/restock", json={"quantity": 5}, headers=clerk).status_code == 403
    now = product(api, clerk, item["id"])
    assert now["price_cents"] == 300 and now["stock"] == 4
    assert api.get("/products", params={"q": sku}, headers=manager).json() == []


def test_restocking_adds_to_the_stock_and_is_recorded_oldest_first(api):
    """Brief: "`POST /products/{id}/restock` with `{"quantity"}` (an integer above 0) adds it to the stock and answers
    201 with `{"product_id", "quantity", "by"}`, `by` being the username. `GET /products/{id}/restocks` lists them,
    oldest first."""
    name, manager = sign_up_and_in(api, "manager")
    item = make_product(api, manager, stock=3)
    first = api.post(f"/products/{item['id']}/restock", json={"quantity": 7}, headers=manager)
    assert first.status_code == 201, first.text
    assert {k: first.json()[k] for k in ("product_id", "quantity", "by")} == {"product_id": item["id"], "quantity": 7,
                                                                              "by": name}
    assert api.post(f"/products/{item['id']}/restock", json={"quantity": 2}, headers=manager).status_code == 201
    assert api.post(f"/products/{item['id']}/restock", json={"quantity": 0}, headers=manager).status_code in (400, 422)
    assert product(api, manager, item["id"])["stock"] == 12
    listed = api.get(f"/products/{item['id']}/restocks", headers=manager)
    assert listed.status_code == 200
    assert [(r["quantity"], r["by"]) for r in listed.json()] == [(7, name), (2, name)]


def test_a_manager_changes_a_product(api):
    """Brief: "`PATCH /products/{id}` changes any field but `id` and `stock`."
    """
    _, manager = sign_up_and_in(api, "manager")
    item = make_product(api, manager, price_cents=100)
    changed = api.patch(f"/products/{item['id']}", json={"name": "Renamed", "price_cents": 150, "category": "new"},
                        headers=manager)
    assert changed.status_code == 200, changed.text
    now = product(api, manager, item["id"])
    assert (now["name"], now["price_cents"], now["category"]) == ("Renamed", 150, "new")


def test_products_are_found_by_name_or_sku_ignoring_case_and_by_category(api):
    """Brief: "`GET /products` filters by `q` (in the name or SKU, ignoring case), `category`"."""
    _, manager = sign_up_and_in(api, "manager")
    word = uuid.uuid4().hex[:8]
    by_name = make_product(api, manager, name=f"Big {word.upper()} jar", category=f"jars-{word}")
    by_sku = make_product(api, manager, sku=f"{word}-77", category=f"tins-{word}")
    make_product(api, manager)
    assert sorted(_ids(api.get("/products", params={"q": word}, headers=manager))) == sorted([by_name["id"], by_sku["id"]])
    assert _ids(api.get("/products", params={"category": f"tins-{word}"}, headers=manager)) == [by_sku["id"]]


def test_low_stock_lists_products_at_or_below_their_reorder_level(api):
    """Brief: "`low_stock=true` (stock at or below the reorder level)"."""
    _, manager = sign_up_and_in(api, "manager")
    category = f"low-{uuid.uuid4().hex[:8]}"
    below = make_product(api, manager, category=category, stock=1, reorder_level=3)
    at = make_product(api, manager, category=category, stock=3, reorder_level=3)
    make_product(api, manager, category=category, stock=4, reorder_level=3)
    found = _ids(api.get("/products", params={"category": category, "low_stock": "true"}, headers=manager))
    assert sorted(found) == sorted([below["id"], at["id"]])


def test_an_order_takes_its_quantities_off_the_stock(api):
    """Brief: "`POST /orders` with `{"customer", "lines": [{"product_id", "quantity"}]}` answers 201 with `{"id",
    "customer", "status", "lines", "total_cents", "by"}`, status `placed` and each line with its `unit_price_cents`.
    It takes each line's quantity off its product's stock."""
    _, manager = sign_up_and_in(api, "manager")
    clerk_name, clerk = sign_up_and_in(api, "clerk")
    tea = make_product(api, manager, price_cents=350, stock=10)
    cups = make_product(api, manager, price_cents=1200, stock=4)
    made = place_order(api, clerk, [(tea, 3), (cups, 2)], customer="Grace")
    assert made.status_code == 201, made.text
    order = made.json()
    assert isinstance(order["id"], int) and order["status"] == "placed" and order["customer"] == "Grace"
    assert order["by"] == clerk_name and order["total_cents"] == 3 * 350 + 2 * 1200
    assert sorted((l["product_id"], l["quantity"], l["unit_price_cents"]) for l in order["lines"]) == sorted(
        [(tea["id"], 3, 350), (cups["id"], 2, 1200)])
    assert product(api, clerk, tea["id"])["stock"] == 7 and product(api, clerk, cups["id"])["stock"] == 2


def test_an_order_asking_for_more_than_the_stock_is_refused_whole(api):
    """Brief: "If any line asks for more than is in stock, the whole order is refused with 409 and no stock
    changes."
    """
    _, manager = sign_up_and_in(api, "manager")
    _, clerk = sign_up_and_in(api, "clerk")
    plenty = make_product(api, manager, stock=10)
    scarce = make_product(api, manager, stock=2)
    customer = f"cust-{uuid.uuid4().hex[:8]}"
    assert place_order(api, clerk, [(plenty, 4), (scarce, 3)], customer=customer).status_code == 409
    assert product(api, clerk, plenty["id"])["stock"] == 10 and product(api, clerk, scarce["id"])["stock"] == 2
    assert api.get("/orders", params={"customer": customer}, headers=clerk).json() == []
    assert place_order(api, clerk, [(plenty, 4), (scarce, 2)], customer=customer).status_code == 201
    assert product(api, clerk, scarce["id"])["stock"] == 0


def test_malformed_order_lines_are_refused(api):
    """Brief: "An unknown product answers 404 or 422; no lines or a quantity below 1, 400 or 422."
    """
    _, manager = sign_up_and_in(api, "manager")
    item = make_product(api, manager, stock=5)
    customer = f"cust-{uuid.uuid4().hex[:8]}"
    unknown = api.post("/orders", json={"customer": customer, "lines": [{"product_id": 987654321, "quantity": 1}]},
                       headers=manager)
    assert unknown.status_code in (404, 422)
    assert api.post("/orders", json={"customer": customer, "lines": []}, headers=manager).status_code in (400, 422)
    assert place_order(api, manager, [(item, 0)], customer=customer).status_code in (400, 422)
    assert place_order(api, manager, [(item, -2)], customer=customer).status_code in (400, 422)
    assert product(api, manager, item["id"])["stock"] == 5
    assert api.get("/orders", params={"customer": customer}, headers=manager).json() == []


def test_an_order_keeps_the_prices_it_was_placed_at(api):
    """Brief: "An order keeps the prices it was placed at."
    """
    _, manager = sign_up_and_in(api, "manager")
    item = make_product(api, manager, price_cents=400)
    customer = f"cust-{uuid.uuid4().hex[:8]}"
    order = place_order(api, manager, [(item, 2)], customer=customer).json()
    api.patch(f"/products/{item['id']}", json={"price_cents": 900}, headers=manager)
    (listed,) = api.get("/orders", params={"customer": customer}, headers=manager).json()
    assert listed["id"] == order["id"] and listed["total_cents"] == 800
    assert listed["lines"][0]["unit_price_cents"] == 400


def test_cancelling_an_order_puts_its_stock_back_once(api):
    """Brief: "`POST /orders/{id}/cancel` answers 200 with the order, status `cancelled`, and puts its stock back;
    cancelling it again answers 409."
    """
    _, manager = sign_up_and_in(api, "manager")
    item = make_product(api, manager, stock=6)
    order = place_order(api, manager, [(item, 4)]).json()
    cancelled = api.post(f"/orders/{order['id']}/cancel", headers=manager)
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "cancelled"
    assert product(api, manager, item["id"])["stock"] == 6
    assert api.post(f"/orders/{order['id']}/cancel", headers=manager).status_code == 409
    assert product(api, manager, item["id"])["stock"] == 6


def test_orders_are_listed_newest_first_and_filtered(api):
    """Brief: "`GET /orders` lists orders, newest first, filtered by `status` and `customer` (ignoring case)."
    """
    _, manager = sign_up_and_in(api, "manager")
    item = make_product(api, manager, stock=20)
    customer = f"Cust-{uuid.uuid4().hex[:8]}"
    first = place_order(api, manager, [(item, 1)], customer=customer).json()
    second = place_order(api, manager, [(item, 1)], customer=customer).json()
    third = place_order(api, manager, [(item, 1)], customer=customer).json()
    place_order(api, manager, [(item, 1)], customer=f"Someone {uuid.uuid4().hex[:8]}")
    api.post(f"/orders/{second['id']}/cancel", headers=manager)
    assert _ids(api.get("/orders", params={"customer": customer.lower()}, headers=manager)) == [
        third["id"], second["id"], first["id"]]
    placed = api.get("/orders", params={"customer": customer.upper(), "status": "placed"}, headers=manager)
    assert _ids(placed) == [third["id"], first["id"]]
    newest = _ids(api.get("/orders", headers=manager))
    assert newest.index(third["id"]) < newest.index(second["id"]) < newest.index(first["id"])


def test_the_summary_counts_placed_orders_only(fresh_api):
    """Brief: "`GET /reports/summary` answers `{"orders_placed", "revenue_cents", "units_sold", "top_products",
    "low_stock"}` over placed orders, not cancelled ones: `top_products` the five best-selling products as
    `{"product_id", "units"}`, most units first, and `low_stock` the ids of products at or below their reorder
    level."""
    api = fresh_api
    _, manager = sign_up_and_in(api, "manager")
    a = make_product(api, manager, price_cents=100, stock=20, reorder_level=2)
    b = make_product(api, manager, price_cents=1000, stock=20, reorder_level=2)
    c = make_product(api, manager, price_cents=50, stock=6, reorder_level=2)
    make_product(api, manager, price_cents=70, stock=20, reorder_level=2)
    assert place_order(api, manager, [(a, 5), (b, 1)]).status_code == 201
    assert place_order(api, manager, [(c, 4), (b, 1)]).status_code == 201
    dropped = place_order(api, manager, [(b, 9)]).json()
    assert api.post(f"/orders/{dropped['id']}/cancel", headers=manager).status_code == 200
    summary = api.get("/reports/summary", headers=manager)
    assert summary.status_code == 200, summary.text
    body = summary.json()
    assert body["orders_placed"] == 2 and body["units_sold"] == 11
    assert body["revenue_cents"] == 5 * 100 + 1000 + 4 * 50 + 1000
    top = [(row["product_id"], row["units"]) for row in body["top_products"] if row["units"]]
    assert top == [(a["id"], 5), (c["id"], 4), (b["id"], 2)]
    assert body["low_stock"] == [c["id"]]


def test_the_api_is_documented_with_openapi(api):
    """Brief: "`GET /openapi.json` is the OpenAPI document"."""
    doc = api.get("/openapi.json")
    assert doc.status_code == 200
    body = doc.json()
    assert str(body.get("openapi", "")).startswith("3") or str(body.get("swagger", "")).startswith("2")
    assert any(path.startswith("/orders") for path in body.get("paths", {}))


def test_the_web_ui_is_served_at_the_root(api):
    """Brief: "`GET /` serves the web UI"."""
    page = api.get("/", follow_redirects=True)
    assert page.status_code == 200
    assert "text/html" in page.headers.get("content-type", "")
    assert "<html" in page.text.lower() or "<!doctype html" in page.text.lower()


def test_accounts_products_and_orders_survive_a_restart(api, service):
    """Brief: "Accounts, products and orders survive a restart."
    """
    name, manager = sign_up_and_in(api, "manager")
    item = make_product(api, manager, stock=9)
    customer = f"cust-{uuid.uuid4().hex[:8]}"
    order = place_order(api, manager, [(item, 4)], customer=customer).json()
    service.restart()
    again = {"Authorization": f"Bearer {log_in(api, name)['access_token']}"}
    assert product(api, again, item["id"])["stock"] == 5
    assert _ids(api.get("/orders", params={"customer": customer}, headers=again)) == [order["id"]]
