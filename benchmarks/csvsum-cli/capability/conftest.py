"""Runs the program the way its brief says (`python -m csvsum <file>`, `--json`) and reads its summary.

The brief names the command and the `--json` option, and nothing about the JSON's shape or the readable summary's
layout. So the JSON is read in any of the usual shapes: the columns as an object keyed by the header names or as an
array of objects each naming its column, at the top or inside a wrapper; each statistic by the usual spellings of the
brief's own words (empty, smallest/min, largest/max, total/sum, average/mean, different/distinct/unique, most
common/mode/top); the row count by the usual spellings at the shallowest level outside the columns. The readable
summary is held only to what a reader would look for in it: the column names and the numbers.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

PRODUCT = os.environ["PRODUCT_DIR"]
MODULE = os.environ.get("BENCH_MODULE") or "csvsum"

SHOP = (
    "order,product,quantity,price,country\n"
    '1001,"Mug, large",2,12.50,NL\n'
    "1002,Tea towel,1,7.00,DE\n"
    '1003,"Mug, large",,12.50,NL\n'
    "1004,Coaster set,4,9.00,\n"
    '1005,"Mug, large",3,12.50,NL\n'
    "1006,Tea towel,5,6.50,BE\n"
)
SHOP_COLUMNS = ["order", "product", "quantity", "price", "country"]
SUPPLIER = "sku;stock;supplier\nA-1;10;Acme\nA-2;;Acme\nB-7;25;Bolt\n"
SUPPLIER_COLUMNS = ["sku", "stock", "supplier"]

_NAME_KEYS = ("name", "column", "columnname", "field", "header", "col", "title", "key")
_ROW_KEYS = ("rows", "rowcount", "rowscount", "numrows", "nrows", "totalrows", "datarows", "records", "recordcount",
             "numrecords", "totalrecords", "count", "lines", "n")


def run(*args: str, stdin: str | None = None) -> subprocess.CompletedProcess:
    path = os.pathsep.join(p for p in (PRODUCT, str(Path(PRODUCT) / "src"), os.environ.get("PYTHONPATH", "")) if p)
    return subprocess.run([sys.executable, "-m", MODULE, *args], input=stdin, capture_output=True, text=True,
                          env={**os.environ, "PYTHONPATH": path}, cwd=PRODUCT, timeout=60)


def write(tmp_path: Path, text: str | bytes, name: str = "data.csv") -> str:
    path = tmp_path / name
    if isinstance(text, bytes):
        path.write_bytes(text)
    else:
        path.write_text(text, encoding="utf-8")
    return str(path)


def summary_json(path: str) -> object:
    done = run(path, "--json")
    assert done.returncode == 0, done.stderr[-800:]
    return json.loads(done.stdout)


def norm(key) -> str:
    return re.sub(r"[^a-z0-9]", "", str(key).lower())


def number(value) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return None
    return None


def _name_of(entry: dict, wanted: set[str]) -> str | None:
    for key, value in entry.items():
        if norm(key) in _NAME_KEYS and isinstance(value, str) and value in wanted:
            return value
    return next((v for v in entry.values() if isinstance(v, str) and v in wanted), None)


def columns_of(doc, names: list[str]) -> dict[str, dict]:
    """Header name -> that column's statistics, wherever the JSON keeps them; {} when it has no such part."""
    wanted = set(names)

    def walk(node, depth: int):
        if depth > 6:
            return None
        if isinstance(node, dict):
            if wanted <= set(node) and all(isinstance(node[n], dict) for n in wanted):
                return {n: node[n] for n in names}
            for value in node.values():
                found = walk(value, depth + 1)
                if found:
                    return found
        elif isinstance(node, list):
            if node and all(isinstance(entry, dict) for entry in node):
                found = {}
                for entry in node:
                    name = _name_of(entry, wanted)
                    if name is not None and name not in found:
                        found[name] = entry
                if wanted <= set(found):
                    return found
            for value in node:
                found = walk(value, depth + 1)
                if found:
                    return found
        return None

    return walk(doc, 0) or {}


def flat(stats: dict) -> dict[str, object]:
    """A column's statistics with nested groups (`{"numeric": {"min": 1}}`) lifted up, keys normalised."""
    out: dict[str, object] = {}
    for key, value in stats.items():
        out.setdefault(norm(key), value)
    for value in stats.values():
        if isinstance(value, dict):
            for key, inner in flat(value).items():
                out.setdefault(key, inner)
    return out


def _negated(key: str) -> bool:
    return key.startswith(("non", "not"))


STATISTICS = {
    "empty": lambda k: any(w in k for w in ("empty", "blank", "missing", "null")) and not _negated(k),
    "min": lambda k: k in ("min", "minimum", "smallest", "lowest", "minvalue", "minval"),
    "max": lambda k: k in ("max", "maximum", "largest", "highest", "maxvalue", "maxval"),
    "total": lambda k: k in ("sum", "total", "totalvalue", "sumvalue", "sumofvalues"),
    "average": lambda k: any(w in k for w in ("mean", "average", "avg")),
    "distinct": lambda k: any(w in k for w in ("distinct", "unique", "different")) and not _negated(k),
    "most_common": lambda k: any(w in k for w in ("common", "frequent", "mode")) or k.startswith("top"),
}


def stat(stats: dict, which: str):
    """One statistic of a column by the usual spellings of the brief's word for it; None when it has none."""
    match = STATISTICS[which]
    read = _a_value if which == "most_common" else number
    # The first match that holds such a value: `most_common_count` beside `most_common` is not the value.
    return next((read(v) for k, v in flat(stats).items() if match(k) and read(v) is not None), None)


def _a_value(found):
    if isinstance(found, str):
        return found
    if isinstance(found, dict) and len(found) == 1 and number(next(iter(found.values()))) is not None:
        return str(next(iter(found)))  # {"Mug, large": 3}
    if isinstance(found, dict):
        for key in ("value", "name", "item", "mostcommon", "mode", "top"):
            value = next((v for k, v in found.items() if norm(k) == key and isinstance(v, str)), None)
            if value is not None:
                return value
        return next((v for v in found.values() if isinstance(v, str)), None)
    if isinstance(found, list) and found:
        return _a_value(found[0])
    return None


def rows_of(doc, columns: dict[str, dict]):
    """The row count: the shallowest number under a usual spelling outside the columns' statistics."""
    inside = {id(stats) for stats in columns.values()}
    level = [doc]
    while level:
        following = []
        for node in level:
            if id(node) in inside:
                continue
            if isinstance(node, dict):
                hit = next((number(v) for k, v in node.items() if norm(k) in _ROW_KEYS and number(v) is not None), None)
                if hit is not None:
                    return hit
                following.extend(v for v in node.values() if isinstance(v, (dict, list)))
            elif isinstance(node, list):
                following.extend(v for v in node if isinstance(v, (dict, list)))
        level = following
    return None


def numbers_in(text: str) -> list[float]:
    return [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", text)]


def shows(text: str, value: float) -> bool:
    return any(abs(n - value) < 0.01 for n in numbers_in(text))
