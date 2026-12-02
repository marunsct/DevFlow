"""Reference implementation of the expenses-api benchmark (standard library only).

GET /expenses, POST /expenses, GET|PATCH|PUT|DELETE /expenses/<id>, GET /totals ({category: total}).
Amounts are kept in cents; the data is a JSON file in DATA_DIR.
"""
import json
import os
import re
import threading
from datetime import date
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATA = Path(os.environ.get("DATA_DIR", "data")) / "expenses.json"
LOCK = threading.Lock()
DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def load():
    return json.loads(DATA.read_text()) if DATA.exists() else {"next": 1, "expenses": []}


def store(db):
    DATA.parent.mkdir(parents=True, exist_ok=True)
    tmp = DATA.with_suffix(".tmp")
    tmp.write_text(json.dumps(db))
    tmp.replace(DATA)


DB = load()


def public(expense):
    out = {k: v for k, v in expense.items() if k != "cents"}
    out["amount"] = float(Decimal(expense["cents"]) / 100)
    return out


def cents_of(value):
    """The amount in cents, or None when it is not a positive number of euros with at most two decimals."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        amount = Decimal(str(value))
    except InvalidOperation:
        return None
    if not amount.is_finite() or amount <= 0 or amount != amount.quantize(Decimal("0.01")):
        return None
    return int(amount * 100)


def valid_day(value):
    if not isinstance(value, str) or not DAY.match(value):
        return False
    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False


def checked(body, whole):
    """The expense's fields from a body, or an error. `whole` asks for amount and category (a create or a PUT)."""
    fields = {}
    if whole or "amount" in body:
        cents = cents_of(body.get("amount"))
        if cents is None:
            return None, "amount must be a number above zero, in euros with at most two decimals"
        fields["cents"] = cents
    if whole or "category" in body:
        category = body.get("category")
        if not isinstance(category, str) or not category.strip():
            return None, "category is required"
        fields["category"] = category.strip()
    if whole or "date" in body:
        day = body.get("date")
        if day is None:
            day = date.today().isoformat()
        if not valid_day(day):
            return None, "date must be a real day written YYYY-MM-DD"
        fields["date"] = day
    if whole or "note" in body:
        note = body.get("note")
        if note is not None and not isinstance(note, str):
            return None, "note must be text"
        fields["note"] = note or ""
    return fields, None


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, code, body=None):
        payload = b"" if body is None else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _body(self):
        try:
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"null")
        except ValueError:
            return None
        return data if isinstance(data, dict) else None

    def _id(self):
        match = re.fullmatch(r"/expenses/(\d+)/?", self.path.split("?")[0])
        return int(match.group(1)) if match else None

    def _find(self, expense_id):
        return next((e for e in DB["expenses"] if e["id"] == expense_id), None)

    def do_GET(self):
        path = self.path.split("?")[0].rstrip("/") or "/"
        with LOCK:
            if path == "/":
                return self._send(200, {"service": "expenses", "routes": ["/expenses", "/expenses/{id}", "/totals"]})
            if path == "/expenses":
                return self._send(200, [public(e) for e in DB["expenses"]])
            if path == "/totals":
                totals = {}
                for e in DB["expenses"]:
                    totals[e["category"]] = totals.get(e["category"], 0) + e["cents"]
                return self._send(200, {c: float(Decimal(t) / 100) for c, t in totals.items()})
            expense_id = self._id()
            expense = self._find(expense_id) if expense_id is not None else None
            if expense is None:
                return self._send(404, {"error": "no such expense"})
            return self._send(200, public(expense))

    def do_POST(self):
        if self.path.split("?")[0].rstrip("/") != "/expenses":
            return self._send(404, {"error": "not found"})
        body = self._body()
        if body is None:
            return self._send(400, {"error": "the body must be a JSON object"})
        fields, error = checked(body, whole=True)
        if error:
            return self._send(422, {"error": error})
        with LOCK:
            expense = {"id": DB["next"], **fields}
            DB["next"] += 1
            DB["expenses"].append(expense)
            store(DB)
        return self._send(201, public(expense))

    def _change(self, whole):
        expense_id = self._id()
        with LOCK:
            expense = self._find(expense_id) if expense_id is not None else None
            if expense is None:
                return self._send(404, {"error": "no such expense"})
            body = self._body()
            if body is None:
                return self._send(400, {"error": "the body must be a JSON object"})
            fields, error = checked(body, whole=whole)
            if error:
                return self._send(422, {"error": error})
            expense.update(fields)
            store(DB)
            return self._send(200, public(expense))

    def do_PATCH(self):
        return self._change(whole=False)

    def do_PUT(self):
        return self._change(whole=True)

    def do_DELETE(self):
        expense_id = self._id()
        with LOCK:
            expense = self._find(expense_id) if expense_id is not None else None
            if expense is None:
                return self._send(404, {"error": "no such expense"})
            DB["expenses"].remove(expense)
            store(DB)
        return self._send(204)


if __name__ == "__main__":
    server = ThreadingHTTPServer((os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", "8000"))), Handler)
    server.serve_forever()
