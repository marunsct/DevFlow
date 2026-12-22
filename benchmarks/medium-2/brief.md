# Product Brief: Shop Stock and Orders

## Overview
A small shop's web application for its products and stock, customer orders and sales. Managers look after the catalogue and the stock; clerks take orders.

## Requirements
1. **User Interface**: a web page, served by the same service as the API, where staff sign in, search products, take orders and see the sales summary
2. **Features**:
   - Registration and sign-in with a role, manager or clerk (JWT-based, with refresh)
   - Products with a unique SKU, a name, a category, a price and a stock level
   - Restocking a product, recorded with who added how many
   - Orders of one or more products for a named customer, and cancelling them
   - Search and filter products and orders, and a sales summary
3. **API**: RESTful, documented with OpenAPI, with proper error handling

## Interface
- JSON over HTTP; money is in integer cents. An error answers 4xx with a JSON body, never 500.
- `POST /auth/register` with `{"username", "password", "role"}` answers 201 with `{"username", "role"}`, 409 when the username is taken, or 400/422 when a field is missing or the role is neither `manager` nor `clerk`.
- `POST /auth/login` answers 200 with `{"access_token", "refresh_token"}`, or 401 when they do not match an account. `POST /auth/refresh` with `{"refresh_token"}` answers 200 with a new `access_token`, or 401.
- Every other request but `/`, `/health` and `/openapi.json` sends `Authorization: Bearer <access_token>`; without a valid one it answers 401.
- A product is `{"id": <integer>, "sku", "name", "category", "price_cents", "stock", "reorder_level"}`. `POST /products` answers 201 with it; `PATCH /products/{id}` changes any field but `id` and `stock`. A SKU already in use answers 409; a price below 1 or a negative stock or reorder level, 400 or 422.
- `POST /products/{id}/restock` with `{"quantity"}` (an integer above 0) adds it to the stock and answers 201 with `{"product_id", "quantity", "by"}`, `by` being the username. `GET /products/{id}/restocks` lists them, oldest first.
- Only a manager may create or change a product or restock it; a clerk gets 403 and nothing changes.
- `GET /products` filters by `q` (in the name or SKU, ignoring case), `category` and `low_stock=true` (stock at or below the reorder level).
- `POST /orders` with `{"customer", "lines": [{"product_id", "quantity"}]}` answers 201 with `{"id", "customer", "status", "lines", "total_cents", "by"}`, status `placed` and each line with its `unit_price_cents`. It takes each line's quantity off its product's stock.
- If any line asks for more than is in stock, the whole order is refused with 409 and no stock changes. An unknown product answers 404 or 422; no lines or a quantity below 1, 400 or 422.
- An order keeps the prices it was placed at.
- `POST /orders/{id}/cancel` answers 200 with the order, status `cancelled`, and puts its stock back; cancelling it again answers 409.
- `GET /orders` lists orders, newest first, filtered by `status` and `customer` (ignoring case).
- `GET /reports/summary` answers `{"orders_placed", "revenue_cents", "units_sold", "top_products", "low_stock"}` over placed orders, not cancelled ones: `top_products` the five best-selling products as `{"product_id", "units"}`, most units first, and `low_stock` the ids of products at or below their reorder level.
- `GET /openapi.json` is the OpenAPI document, `GET /` serves the web UI, and `GET /health` answers 200.
- Accounts, products and orders survive a restart.
- The project root has a `start.sh` that starts everything on 127.0.0.1 at the port in `PORT`, keeping its data under `DATA_DIR`. Nothing else is set in its environment: any secret it needs it makes and keeps itself.

## Technical Constraints
- Any language and framework
- Passwords are never stored as given
- Two orders placed at once never sell more than is in stock

## Acceptance Criteria
- Stock is always what was restocked minus what placed orders took
- Clerks cannot change the catalogue
- The summary matches the orders
