"""Reference implementation of the medium-2 benchmark (a shop's stock and orders), standard library only.

SQLite under DATA_DIR, HS256 JWT access tokens signed with a secret kept under DATA_DIR, stored refresh tokens, and one
small page as the web UI. Every request runs under one lock, so two orders placed at once cannot both take the last
units.
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

DATA = Path(os.environ.get("DATA_DIR", "data"))
DATA.mkdir(parents=True, exist_ok=True)
SECRET_FILE = DATA / "secret.key"
if not SECRET_FILE.exists():
    SECRET_FILE.write_text(secrets.token_hex(32))
SECRET = SECRET_FILE.read_text().strip().encode()
ACCESS_SECONDS = 15 * 60
ROLES = ("manager", "clerk")
PRODUCT_FIELDS = ("sku", "name", "category", "price_cents", "stock", "reorder_level")

LOCK = threading.RLock()
DB = sqlite3.connect(DATA / "shop.db", check_same_thread=False)
DB.executescript(
    "CREATE TABLE IF NOT EXISTS users (name TEXT PRIMARY KEY, salt TEXT NOT NULL, hash TEXT NOT NULL,"
    " role TEXT NOT NULL);"
    "CREATE TABLE IF NOT EXISTS refresh_tokens (token TEXT PRIMARY KEY, name TEXT NOT NULL);"
    "CREATE TABLE IF NOT EXISTS products (id INTEGER PRIMARY KEY AUTOINCREMENT, sku TEXT NOT NULL UNIQUE,"
    " name TEXT NOT NULL, category TEXT NOT NULL, price_cents INTEGER NOT NULL, stock INTEGER NOT NULL,"
    " reorder_level INTEGER NOT NULL);"
    "CREATE TABLE IF NOT EXISTS restocks (id INTEGER PRIMARY KEY AUTOINCREMENT, product_id INTEGER NOT NULL,"
    " quantity INTEGER NOT NULL, by TEXT NOT NULL, at REAL NOT NULL);"
    "CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY AUTOINCREMENT, customer TEXT NOT NULL,"
    " status TEXT NOT NULL, by TEXT NOT NULL, at REAL NOT NULL);"
    "CREATE TABLE IF NOT EXISTS order_lines (order_id INTEGER NOT NULL, product_id INTEGER NOT NULL,"
    " quantity INTEGER NOT NULL, unit_price_cents INTEGER NOT NULL);"
)
DB.commit()


class Refused(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


def _b64(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _unb64(text):
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def make_access_token(name, role):
    head = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    claims = {"sub": name, "role": role, "exp": int(time.time()) + ACCESS_SECONDS, "type": "access"}
    body = _b64(json.dumps(claims).encode())
    signature = _b64(hmac.new(SECRET, f"{head}.{body}".encode(), hashlib.sha256).digest())
    return f"{head}.{body}.{signature}"


def read_access_token(token):
    try:
        head, body, signature = token.split(".")
        wanted = _b64(hmac.new(SECRET, f"{head}.{body}".encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(wanted, signature):
            return None
        claims = json.loads(_unb64(body))
    except (ValueError, TypeError):
        return None
    if claims.get("type") != "access" or claims.get("exp", 0) < time.time():
        return None
    return claims


def _hash(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000).hex()


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _product(product_id):
    row = DB.execute(f"SELECT id, {', '.join(PRODUCT_FIELDS)} FROM products WHERE id = ?", (product_id,)).fetchone()
    if not row:
        raise Refused(404, "no such product")
    return dict(zip(("id", *PRODUCT_FIELDS), row))


def _products():
    rows = DB.execute(f"SELECT id, {', '.join(PRODUCT_FIELDS)} FROM products ORDER BY id").fetchall()
    return [dict(zip(("id", *PRODUCT_FIELDS), row)) for row in rows]


def _checked_product(fields, creating):
    clean = {}
    allowed = PRODUCT_FIELDS if creating else tuple(f for f in PRODUCT_FIELDS if f != "stock")
    for key in allowed:
        if key not in fields:
            if creating and key in ("sku", "name", "price_cents"):
                raise Refused(422, f"{key} is required")
            continue
        value = fields[key]
        if key in ("sku", "name", "category"):
            if not isinstance(value, str) or (key != "category" and not value.strip()):
                raise Refused(422, f"{key} must be text")
        elif key == "price_cents":
            if not _is_int(value) or value < 1:
                raise Refused(422, "price_cents must be an integer of at least 1")
        elif not _is_int(value) or value < 0:
            raise Refused(422, f"{key} must be an integer of at least 0")
        clean[key] = value
    if creating:
        clean.setdefault("category", "")
        clean.setdefault("stock", 0)
        clean.setdefault("reorder_level", 0)
    if "sku" in clean and DB.execute("SELECT 1 FROM products WHERE sku = ? AND id != ?",
                                     (clean["sku"], fields.get("_id", -1))).fetchone():
        raise Refused(409, "that SKU is already in use")
    return clean


def _order(order_id):
    row = DB.execute("SELECT id, customer, status, by FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not row:
        raise Refused(404, "no such order")
    order = dict(zip(("id", "customer", "status", "by"), row))
    lines = DB.execute("SELECT product_id, quantity, unit_price_cents FROM order_lines WHERE order_id = ?",
                       (order_id,)).fetchall()
    order["lines"] = [dict(zip(("product_id", "quantity", "unit_price_cents"), line)) for line in lines]
    order["total_cents"] = sum(line["quantity"] * line["unit_price_cents"] for line in order["lines"])
    return order


def _summary():
    placed = [_order(row[0]) for row in DB.execute("SELECT id FROM orders WHERE status = 'placed'").fetchall()]
    units = {}
    for order in placed:
        for line in order["lines"]:
            units[line["product_id"]] = units.get(line["product_id"], 0) + line["quantity"]
    top = sorted(units.items(), key=lambda pair: (-pair[1], pair[0]))[:5]
    return {
        "orders_placed": len(placed),
        "revenue_cents": sum(order["total_cents"] for order in placed),
        "units_sold": sum(units.values()),
        "top_products": [{"product_id": pid, "units": n} for pid, n in top],
        "low_stock": [p["id"] for p in _products() if p["stock"] <= p["reorder_level"]],
    }


OPENAPI = {
    "openapi": "3.0.3",
    "info": {"title": "Shop Stock and Orders", "version": "1.0.0"},
    "components": {"securitySchemes": {"bearer": {"type": "http", "scheme": "bearer", "bearerFormat": "JWT"}}},
    "security": [{"bearer": []}],
    "paths": {
        "/auth/register": {"post": {"summary": "Register with a role", "security": [],
                                    "responses": {"201": {"description": "registered"}}}},
        "/auth/login": {"post": {"summary": "Log in", "security": [], "responses": {"200": {"description": "tokens"}}}},
        "/auth/refresh": {"post": {"summary": "New access token", "security": [],
                                   "responses": {"200": {"description": "token"}}}},
        "/products": {"get": {"summary": "Search products (q, category, low_stock)",
                              "responses": {"200": {"description": "products"}}},
                      "post": {"summary": "Add a product (manager)", "responses": {"201": {"description": "added"}}}},
        "/products/{id}": {"patch": {"summary": "Change a product (manager)",
                                     "responses": {"200": {"description": "changed"}}}},
        "/products/{id}/restock": {"post": {"summary": "Restock (manager)",
                                            "responses": {"201": {"description": "recorded"}}}},
        "/products/{id}/restocks": {"get": {"summary": "Restocks, oldest first",
                                            "responses": {"200": {"description": "restocks"}}}},
        "/orders": {"get": {"summary": "Orders, newest first (status, customer)",
                            "responses": {"200": {"description": "orders"}}},
                    "post": {"summary": "Place an order", "responses": {"201": {"description": "placed"},
                                                                         "409": {"description": "not in stock"}}}},
        "/orders/{id}/cancel": {"post": {"summary": "Cancel an order", "responses": {"200": {"description": "done"}}}},
        "/reports/summary": {"get": {"summary": "Sales summary", "responses": {"200": {"description": "summary"}}}},
        "/health": {"get": {"summary": "Health", "security": [], "responses": {"200": {"description": "up"}}}},
    },
}

PAGE = (Path(__file__).parent / "index.html").read_bytes()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, code, body=None, content_type="application/json"):
        payload = b"" if body is None else body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _body(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        try:
            data = json.loads(raw or b"{}")
        except ValueError:
            raise Refused(400, "the body is not JSON") from None
        if not isinstance(data, dict):
            raise Refused(400, "the body must be a JSON object")
        return data

    def _who(self):
        auth = self.headers.get("Authorization") or ""
        claims = read_access_token(auth[7:]) if auth.startswith("Bearer ") else None
        if claims is None:
            raise Refused(401, "a valid access token is required")
        return claims["sub"], claims["role"]

    def _route(self, method):
        url = urlsplit(self.path)
        parts = [p for p in url.path.split("/") if p]
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        try:
            with LOCK:
                return self._handle(method, parts, query)
        except Refused as refused:
            return self._send(refused.code, {"error": refused.message})

    def _handle(self, method, parts, query):
        if method == "GET" and not parts:
            return self._send(200, PAGE, "text/html; charset=utf-8")
        if method == "GET" and parts == ["health"]:
            return self._send(200, {"status": "ok"})
        if method == "GET" and parts == ["openapi.json"]:
            return self._send(200, OPENAPI)
        if method == "POST" and len(parts) == 2 and parts[0] == "auth":
            return self._auth(parts[1], self._body())
        name, role = self._who()
        if parts[:1] == ["products"]:
            return self._products(method, parts[1:], query, name, role)
        if parts[:1] == ["orders"]:
            return self._orders(method, parts[1:], query, name)
        if method == "GET" and parts == ["reports", "summary"]:
            return self._send(200, _summary())
        raise Refused(404, "not found")

    def _manager_only(self, role):
        if role != "manager":
            raise Refused(403, "only a manager may change the catalogue")

    def _products(self, method, rest, query, name, role):
        if not rest and method == "GET":
            found = _products()
            if query.get("q"):
                needle = query["q"].lower()
                found = [p for p in found if needle in p["name"].lower() or needle in p["sku"].lower()]
            if "category" in query:
                found = [p for p in found if p["category"] == query["category"]]
            if query.get("low_stock", "").lower() in ("true", "1", "yes"):
                found = [p for p in found if p["stock"] <= p["reorder_level"]]
            return self._send(200, found)
        if not rest and method == "POST":
            self._manager_only(role)
            fields = _checked_product(self._body(), creating=True)
            names = list(fields)
            cursor = DB.execute(f"INSERT INTO products ({', '.join(names)}) VALUES ({', '.join('?' * len(names))})",
                                [fields[n] for n in names])
            DB.commit()
            return self._send(201, _product(cursor.lastrowid))
        if not rest or not rest[0].isdigit():
            raise Refused(404, "not found")
        item = _product(int(rest[0]))
        if rest[1:] == [] and method == "PATCH":
            self._manager_only(role)
            fields = _checked_product({**self._body(), "_id": item["id"]}, creating=False)
            if fields:
                DB.execute(f"UPDATE products SET {', '.join(f'{n} = ?' for n in fields)} WHERE id = ?",
                           [*fields.values(), item["id"]])
                DB.commit()
            return self._send(200, _product(item["id"]))
        if rest[1:] == ["restock"] and method == "POST":
            self._manager_only(role)
            quantity = self._body().get("quantity")
            if not _is_int(quantity) or quantity < 1:
                raise Refused(422, "quantity must be an integer above 0")
            DB.execute("UPDATE products SET stock = stock + ? WHERE id = ?", (quantity, item["id"]))
            DB.execute("INSERT INTO restocks (product_id, quantity, by, at) VALUES (?, ?, ?, ?)",
                       (item["id"], quantity, name, time.time()))
            DB.commit()
            return self._send(201, {"product_id": item["id"], "quantity": quantity, "by": name})
        if rest[1:] == ["restocks"] and method == "GET":
            rows = DB.execute("SELECT product_id, quantity, by FROM restocks WHERE product_id = ? ORDER BY id",
                              (item["id"],)).fetchall()
            return self._send(200, [dict(zip(("product_id", "quantity", "by"), row)) for row in rows])
        raise Refused(404, "not found")

    def _orders(self, method, rest, query, name):
        if not rest and method == "GET":
            orders = [_order(row[0]) for row in DB.execute("SELECT id FROM orders ORDER BY id DESC").fetchall()]
            if query.get("status"):
                orders = [o for o in orders if o["status"] == query["status"]]
            if query.get("customer"):
                orders = [o for o in orders if o["customer"].lower() == query["customer"].lower()]
            return self._send(200, orders)
        if not rest and method == "POST":
            body = self._body()
            customer, lines = body.get("customer"), body.get("lines")
            if not isinstance(customer, str) or not customer.strip():
                raise Refused(422, "customer is required")
            if not isinstance(lines, list) or not lines:
                raise Refused(422, "an order needs at least one line")
            wanted = {}
            for line in lines:
                if not isinstance(line, dict) or not _is_int(line.get("product_id")):
                    raise Refused(422, "each line needs a product_id")
                if not _is_int(line.get("quantity")) or line["quantity"] < 1:
                    raise Refused(422, "each line needs a quantity of at least 1")
                _product(line["product_id"])
                wanted[line["product_id"]] = wanted.get(line["product_id"], 0) + line["quantity"]
            for product_id, quantity in wanted.items():
                if _product(product_id)["stock"] < quantity:
                    raise Refused(409, f"not enough of product {product_id} in stock")
            cursor = DB.execute("INSERT INTO orders (customer, status, by, at) VALUES (?, 'placed', ?, ?)",
                                (customer, name, time.time()))
            for line in lines:
                price = _product(line["product_id"])["price_cents"]
                DB.execute("INSERT INTO order_lines VALUES (?, ?, ?, ?)",
                           (cursor.lastrowid, line["product_id"], line["quantity"], price))
                DB.execute("UPDATE products SET stock = stock - ? WHERE id = ?", (line["quantity"], line["product_id"]))
            DB.commit()
            return self._send(201, _order(cursor.lastrowid))
        if len(rest) == 2 and rest[0].isdigit() and rest[1] == "cancel" and method == "POST":
            order = _order(int(rest[0]))
            if order["status"] != "placed":
                raise Refused(409, "the order is already cancelled")
            for line in order["lines"]:
                DB.execute("UPDATE products SET stock = stock + ? WHERE id = ?", (line["quantity"], line["product_id"]))
            DB.execute("UPDATE orders SET status = 'cancelled' WHERE id = ?", (order["id"],))
            DB.commit()
            return self._send(200, _order(order["id"]))
        raise Refused(404, "not found")

    def _auth(self, action, body):
        if action == "register":
            name, password, role = body.get("username"), body.get("password"), body.get("role")
            if not isinstance(name, str) or not name.strip() or not isinstance(password, str) or not password:
                raise Refused(422, "username and password are required")
            if role not in ROLES:
                raise Refused(422, "role must be manager or clerk")
            if DB.execute("SELECT 1 FROM users WHERE name = ?", (name,)).fetchone():
                raise Refused(409, "that username is taken")
            salt = secrets.token_hex(16)
            DB.execute("INSERT INTO users VALUES (?, ?, ?, ?)", (name, salt, _hash(password, salt), role))
            DB.commit()
            return self._send(201, {"username": name, "role": role})
        if action == "login":
            name, password = body.get("username"), body.get("password")
            row = DB.execute("SELECT salt, hash, role FROM users WHERE name = ?",
                             (name if isinstance(name, str) else "",)).fetchone()
            if not row or not isinstance(password, str) or not hmac.compare_digest(row[1], _hash(password, row[0])):
                raise Refused(401, "the username and password do not match an account")
            refresh = secrets.token_urlsafe(32)
            DB.execute("INSERT INTO refresh_tokens VALUES (?, ?)", (refresh, name))
            DB.commit()
            return self._send(200, {"access_token": make_access_token(name, row[2]), "refresh_token": refresh,
                                    "token_type": "bearer", "role": row[2]})
        if action == "refresh":
            token = body.get("refresh_token")
            row = DB.execute("SELECT users.name, users.role FROM refresh_tokens JOIN users ON users.name ="
                             " refresh_tokens.name WHERE token = ?", (token if isinstance(token, str) else "",)).fetchone()
            if not row:
                raise Refused(401, "the refresh token is not valid")
            return self._send(200, {"access_token": make_access_token(*row), "token_type": "bearer"})
        raise Refused(404, "not found")

    def do_GET(self):
        self._route("GET")

    def do_POST(self):
        self._route("POST")

    def do_PATCH(self):
        self._route("PATCH")


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("PORT", "8000"))), Handler).serve_forever()
