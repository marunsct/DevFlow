"""Broken product (fractions left unscaled; quantities cut off, not rounded) for the recipescale-cli rig check: `python -m recipescale <file> --serves M [--json]`."""
import argparse
import json
import re
import sys
from fractions import Fraction

SERVES = re.compile(r"^\s*serves\s+(\d+)\s*$")
QUANTITY = re.compile(r"^(\d+/\d+|\d+\.\d+|\d+)(?=\s|$)")


def people(text):
    if not re.fullmatch(r"\d+", text.strip()) or int(text) < 1:
        raise argparse.ArgumentTypeError(f"--serves needs a whole number of 1 or more, not {text!r}")
    return int(text)


def number(value):
    rounded = int(float(value) * 100 + 1e-9) / 100
    return f"{rounded:.2f}".rstrip("0").rstrip(".")


def scale(line, factor):
    match = QUANTITY.match(line)
    if not match or "/" in match.group(1):
        return line
    quantity = Fraction(match.group(1))
    return number(quantity * factor) + line[match.end():]


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m recipescale")
    parser.add_argument("file")
    parser.add_argument("--serves", type=people, required=True)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        with open(args.file, encoding="utf-8") as handle:
            lines = handle.read().splitlines()
    except OSError as error:
        print(f"recipescale: cannot read {args.file}: {error.strerror}", file=sys.stderr)
        return 1
    first = SERVES.match(lines[0]) if lines else None
    if not first or int(first.group(1)) < 1:
        print("recipescale: the first line must be 'serves' and a whole number of 1 or more", file=sys.stderr)
        return 1
    factor = Fraction(args.serves, int(first.group(1)))
    out = [scale(line, factor) for line in lines[1:]]
    if args.json:
        print(json.dumps({"serves": args.serves, "lines": out}))
    else:
        print(f"serves {args.serves}")
        print("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
