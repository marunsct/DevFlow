"""The wiring layer and the only module that touches the process."""

import argparse
import sys

from csvsum.reader import CsvReadError, read_csv_file
from csvsum.summary import build_summary
from csvsum.render import format_error, render_json, render_text


PROGRAM = "csvsum"
EPILOG = (
    "Notes: a column counts as numeric when every non-empty cell is a "
    "finite number; when several values tie for most frequent, the value "
    "that appears first in the file is reported."
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROGRAM,
        description="Summarize a CSV file: row count, empty cells and per-column statistics.",
        epilog=EPILOG,
    )
    parser.add_argument("file", metavar="FILE", help="path to the CSV file to summarize")
    parser.add_argument(
        "--json",
        action="store_true",
        help="print the summary as JSON instead of the readable text",
    )
    return parser


def run(argv: list[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        parsed = read_csv_file(args.file)
    except CsvReadError as exc:
        reason = str(exc.args[0])
        sys.stderr.write(format_error(reason, args.file) + "\n")
        return 1
    except UnicodeDecodeError:
        reason = "not valid UTF-8"
        sys.stderr.write(format_error(reason, args.file) + "\n")
        return 1
    except OSError:
        reason = "cannot read file"
        sys.stderr.write(format_error(reason, args.file) + "\n")
        return 1

    summary = build_summary(args.file, parsed.delimiter, parsed.header, parsed.rows)

    if args.json:
        output = render_json(summary)
    else:
        output = render_text(summary) + "\n"

    sys.stdout.write(output)
    return 0


def main(argv: list[str] | None = None) -> int:
    return run(argv if argv is not None else sys.argv[1:])
