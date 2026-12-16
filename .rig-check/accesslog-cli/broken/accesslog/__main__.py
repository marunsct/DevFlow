"""Broken product (query strings kept in paths; ties left in first-seen order) for the accesslog-cli rig check: `python -m accesslog <file> [--top N] [--json]`."""
import argparse
import json
import re
import sys
from collections import Counter

LINE = re.compile(r'^(\S+) (\S+) (\S+) \[([^\]]+)\] "(\S+) (\S+)(?: [^"]*)?" (\d{3}) (\d+|-)$')


def positive(text):
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"--top needs a whole number of 1 or more, not {text!r}")
    if value < 1:
        raise argparse.ArgumentTypeError(f"--top needs a whole number of 1 or more, not {text!r}")
    return value


def summarise(lines, top):
    requests = skipped = size = 0
    statuses, paths = Counter(), Counter()
    for raw in lines:
        text = raw.rstrip("\r\n")
        if not text:
            continue
        match = LINE.match(text.strip())
        if not match:
            skipped += 1
            continue
        requests += 1
        statuses[match.group(7)] += 1
        paths[match.group(6)] += 1
        size += 0 if match.group(8) == "-" else int(match.group(8))
    ranked = sorted(paths.items(), key=lambda item: -item[1])[:top]
    return {"requests": requests, "skipped": skipped, "bytes": size, "statuses": dict(statuses),
            "top_paths": [{"path": p, "count": n} for p, n in ranked]}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m accesslog")
    parser.add_argument("file")
    parser.add_argument("--top", type=positive, default=5)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        with open(args.file, encoding="utf-8", errors="replace") as handle:
            found = summarise(handle, args.top)
    except OSError as error:
        print(f"accesslog: cannot read {args.file}: {error.strerror}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(found))
        return 0
    print(f"Requests: {found['requests']} (skipped lines: {found['skipped']}, bytes: {found['bytes']})")
    print("Status codes:")
    for code, count in sorted(found["statuses"].items()):
        print(f"  {code}: {count}")
    print("Top paths:")
    for row in found["top_paths"]:
        print(f"  {row['count']:>6}  {row['path']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
