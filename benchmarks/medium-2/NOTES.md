# medium-2: what it is for

The second **medium** family in the **capability lane** (combined improvement plan 2026-12-22, item 6 and section 4's
"sixth slot"), the same size and shape as `medium-1` in another domain, so a medium baseline does not rest on one
product: a small shop's products, stock, orders and sales.

**What it probes.** Accounts with a role (manager or clerk) and JWT access tokens with refresh; role-based permission
(only a manager changes the catalogue or restocks; a clerk gets 403 and nothing changes); three related resources
(products, restock records, orders with lines); a rule over quantity (an order takes stock; one line short of stock
refuses the whole order with no stock changed; cancelling puts it back once; orders placed at once never oversell);
prices kept at the time of the order; search and filters on products and orders; newest-first ordering; a sales
summary over placed orders only with a top-five list; an OpenAPI document; a web UI served by the same service;
persistence across a restart.

**Spelled out by the brief** (so the rig reads them as written): every route, JSON field and status code the tests
use, money in integer cents, `start.sh` with `PORT` and `DATA_DIR` only.

**Left open on purpose:** the stack, the token format, error wording, the order of `GET /products`, whether the
`customer` filter matches the whole name or a part (the tests use names no other order contains), ties in
`top_products` (the test has none) and whether products that sold nothing appear in it (the test ignores rows of 0
units), what the UI looks like (the one UI test asks only that `GET /` answers an HTML page).

**How the tests reach the product** (`hidden/conftest.py`, the tasks-api pattern): `sh start.sh` with `PORT` and
`DATA_DIR`, waiting for `GET /health`, one service per session; the restart test stops and starts it on the same port.
The summary is shop-wide, so its one test gets a service of its own with no data (`fresh_api`); every other test
works on products and customers named for itself.

**Sets:** 20 hidden tests (`hidden/test_shop.py`), 6 quality tests (`quality/`, run with the hidden conftest):
password not stored as given, a malformed body is a 4xx, 16 orders at once for 5 in stock sell exactly 5, PATCH cannot
change the stock, a restock quantity must be a whole number, a SKU in use cannot be taken by PATCH. No capability set.

**Proof (2026-12-22).** `reference/` is a standard-library Python service (SQLite under `DATA_DIR`, HS256 JWT signed
with a secret it keeps under `DATA_DIR`, stored refresh tokens, every request under one lock, one HTML page).
`python scripts/bench/rig_check.py medium-2 benchmarks/medium-2/reference`: 20/20 hidden, 6/6 quality. Each broken copy
in `mutants.json` (built with `scripts/bench/mutants.py`) fails exactly the hidden test it names and nothing else: a
short line refuses the order after the lines before it took stock; cancelling keeps the stock taken; orders read
today's prices; a clerk may restock; the summary counts cancelled orders. An empty product passes none.
