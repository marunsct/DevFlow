"""`dupes <folder> [--min-size N] [--json]`."""

from __future__ import annotations

import argparse
import json
import os
import sys

from dupes import find_duplicates, human


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dupes", description="List files with exactly the same contents.")
    parser.add_argument("folder", help="the folder to look through, with every folder inside it")
    parser.add_argument("--min-size", type=int, default=0, metavar="BYTES", help="skip files smaller than this")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.min_size < 0:
        print("dupes: --min-size must be zero or more bytes", file=sys.stderr)
        return 2
    if not os.path.isdir(args.folder):
        print(f"dupes: no such folder: {args.folder}", file=sys.stderr)
        return 1
    result = find_duplicates(args.folder, args.min_size)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    if not result["groups"]:
        print("No duplicate files found.")
        return 0
    for number, group in enumerate(result["groups"], 1):
        print(f"Group {number}: {len(group['files'])} copies of {human(group['size'])}, "
              f"wasting {human(group['wasted'])}")
        for path in group["files"]:
            print(f"  {path}")
        print()
    print(f"Space to get back by keeping one file of every group: {human(result['reclaimable_bytes'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
