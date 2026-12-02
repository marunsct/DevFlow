"""Reference implementation of the csvsum-cli benchmark: `python -m csvsum <file> [--json]` (standard library only)."""
import argparse
import csv
import io
import json
import re
import sys
from collections import Counter
from decimal import Decimal

NUMBER = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?$")
DELIMITERS = (",", ";", "\t", "|")


class NotCsv(Exception):
    pass


def read_text(path):
    try:
        with open(path, "rb") as handle:
            raw = handle.read()
    except OSError as error:
        raise NotCsv(f"cannot read {path}: {error.strerror or error}") from None
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise NotCsv(f"{path} is not a text file in UTF-8, so it cannot be read as CSV") from None
    if "\x00" in text:
        raise NotCsv(f"{path} holds binary data, so it cannot be read as CSV")
    if not text.strip():
        raise NotCsv(f"{path} is empty: it has no header line")
    return text


def delimiter_of(text):
    """The separator the header line uses most, outside quotes; a comma when it uses none."""
    header, quoted = [], False
    for char in text:
        if char == '"':
            quoted = not quoted
        elif char in "\r\n" and not quoted:
            break
        elif not quoted:
            header.append(char)
    counts = {d: header.count(d) for d in DELIMITERS}
    best = max(DELIMITERS, key=lambda d: counts[d])
    return best if counts[best] else ","


def parse(text):
    delimiter = delimiter_of(text)
    try:
        rows = [row for row in csv.reader(io.StringIO(text, newline=""), delimiter=delimiter) if row]
    except csv.Error as error:
        raise NotCsv(f"the file cannot be read as CSV: {error}") from None
    header = [name.strip() or f"column {i + 1}" for i, name in enumerate(rows[0])]
    return delimiter, header, rows[1:]


def plain(value):
    return int(value) if value == value.to_integral_value() else float(value)


def summarise(header, rows):
    columns = {}
    for index, name in enumerate(header):
        cells = [row[index] if index < len(row) else "" for row in rows]
        filled = [cell for cell in cells if cell.strip()]
        stats = {"empty": len(cells) - len(filled)}
        if filled and all(NUMBER.match(cell.strip()) for cell in filled):
            numbers = [Decimal(cell.strip()) for cell in filled]
            total = sum(numbers)
            stats.update(type="number", min=plain(min(numbers)), max=plain(max(numbers)), sum=plain(total),
                         mean=plain(total / len(numbers)))
        else:
            counts = Counter(filled)
            top = counts.most_common(1)
            stats.update(type="text", distinct=len(counts), most_common=top[0][0] if top else None,
                         most_common_count=top[0][1] if top else 0)
        columns[name] = stats
    return {"rows": len(rows), "columns": columns}


def shown(value):
    return format(Decimal(str(value)).quantize(Decimal("0.0001")).normalize(), "f")


def readable(path, delimiter, summary):
    name = {"\t": "tab"}.get(delimiter, f'"{delimiter}"')
    lines = [f"{path}: {summary['rows']} rows, {len(summary['columns'])} columns (separated by {name})", ""]
    for column, stats in summary["columns"].items():
        lines.append(f"{column} ({stats['type']})")
        lines.append(f"  empty cells: {stats['empty']}")
        if stats["type"] == "number":
            lines.append(f"  smallest: {shown(stats['min'])}  largest: {shown(stats['max'])}  "
                         f"total: {shown(stats['sum'])}  average: {shown(stats['mean'])}")
        else:
            common = "(none)" if stats["most_common"] is None else \
                f"{stats['most_common']} ({stats['most_common_count']} times)"
            lines.append(f"  different values: {stats['distinct']}  most common: {common}")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="csvsum", description="Summarise a CSV file.")
    parser.add_argument("file")
    parser.add_argument("--json", action="store_true", help="print the summary as JSON")
    args = parser.parse_args(argv)
    try:
        delimiter, header, rows = parse(read_text(args.file))
    except NotCsv as error:
        print(f"csvsum: error: {error}", file=sys.stderr)
        return 1
    summary = summarise(header, rows)
    if args.json:
        print(json.dumps({"file": args.file, "delimiter": delimiter, **summary}, ensure_ascii=False, indent=2))
    else:
        print(readable(args.file, delimiter, summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
