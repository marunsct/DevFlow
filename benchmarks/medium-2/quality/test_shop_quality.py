"""Quality tests for the medium-2 benchmark: the brief's requirements at their edges.

Scored apart from the hidden tests (`quality_passed` / `quality_total`). Each holds the product to something the brief
already says that the hidden tests do not reach.
"""

import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from conftest import make_product, product, sign_up_and_in


def test_a_password_is_never_stored_as_given(api, service):
    """Brief: "Passwords are never stored as given"."""
    secret = f"plain-{uuid.uuid4().hex}"
    sign_up_and_in(api, "clerk", password=secret)
    for path in Path(service.data_dir).rglob("*"):
        if path.is_file():
            try:
                held = path.read_bytes()
            except FileNotFoundError:
                continue  # removed since the listing (a database's write-ahead log at a checkpoint): nothing kept
            assert secret.encode() not in held, f"{path.name} holds the password as given"


def test_a_malformed_body_is_a_client_error(api):
    """Brief: "An error answers 4xx with a JSON body, never 500."
    """
    _, manager = sign_up_and_in(api, "manager")
    item = make_product(api, manager)
    for path in ("/auth/register", "/auth/login", "/products", "/orders", f"/products/{item['id']}/restock"):
        answer = api.post(path, content=b"{not json", headers={**manager, "Content-Type": "application/json"})
        assert 400 <= answer.status_code < 500, (path, answer.status_code)
    bad_lines = api.post("/orders", json={"customer": "x", "lines": "three cups"}, headers=manager)
    assert 400 <= bad_lines.status_code < 500


def test_orders_placed_at_once_never_sell_more_than_the_stock(api, service):
    """Brief: "Two orders placed at once never sell more than is in stock"."""
    _, manager = sign_up_and_in(api, "manager")
    item = make_product(api, manager, stock=5)

    def order(_):
        with httpx.Client(base_url=service.url, timeout=20) as client:
            body = {"customer": "rush", "lines": [{"product_id": item["id"], "quantity": 1}]}
            return client.post("/orders", json=body, headers=manager).status_code

    with ThreadPoolExecutor(max_workers=8) as pool:
        codes = list(pool.map(order, range(16)))
    assert sorted(codes) == [201] * 5 + [409] * 11
    assert product(api, manager, item["id"])["stock"] == 0


def test_the_stock_cannot_be_changed_by_editing_the_product(api):
    """Brief: "`PATCH /products/{id}` changes any field but `id` and `stock`."
    """
    _, manager = sign_up_and_in(api, "manager")
    item = make_product(api, manager, stock=4)
    api.patch(f"/products/{item['id']}", json={"stock": 400}, headers=manager)
    assert product(api, manager, item["id"])["stock"] == 4


def test_a_restock_quantity_must_be_a_whole_number(api):
    """Brief: "`{"quantity"}` (an integer above 0)"."""
    _, manager = sign_up_and_in(api, "manager")
    item = make_product(api, manager, stock=4)
    for quantity in (1.5, "3", None, -2):
        answer = api.post(f"/products/{item['id']}/restock", json={"quantity": quantity}, headers=manager)
        assert answer.status_code in (400, 422), quantity
    assert product(api, manager, item["id"])["stock"] == 4


def test_a_sku_in_use_cannot_be_taken_by_another_product(api):
    """Brief: "A SKU already in use answers 409"."""
    _, manager = sign_up_and_in(api, "manager")
    first = make_product(api, manager)
    second = make_product(api, manager)
    assert api.patch(f"/products/{second['id']}", json={"sku": first["sku"]}, headers=manager).status_code == 409
    assert product(api, manager, second["id"])["sku"] == second["sku"]
