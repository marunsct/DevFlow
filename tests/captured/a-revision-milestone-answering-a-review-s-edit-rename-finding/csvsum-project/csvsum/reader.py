"""The only module that opens a file: CSV reading and delimiter detection."""

import csv
import dataclasses
import io
import typing


SNIFFER_DELIMITERS = ",;"
EMPTY_FILE_REASON = "file contains no characters"
NO_HEADER_REASON = "no header line"


class CsvReadError(Exception):
    """Raised by read_csv_file for every file-level failure.

    args[0] holds the short reason string with no prefix and no file path;
    cli.run adds those.
    """


@dataclasses.dataclass(frozen=True)
class ParsedFile:
    """Parsed content of one CSV file, before any statistics."""

    delimiter: str
    header: list[str]
    rows: list[list[str]]


def detect_delimiter(text: str) -> str:
    """Detect the delimiter character from the file's full text.

    Returns "," or ";". Never raises.
    """
    try:
        dialect = csv.Sniffer().sniff(text, delimiters=SNIFFER_DELIMITERS)
        return dialect.delimiter
    except csv.Error:
        pass

    first_line = text.split("\n", 1)[0]
    if not first_line:
        return ","

    comma_count = first_line.count(",")
    semicolon_count = first_line.count(";")

    if semicolon_count > comma_count:
        return ";"
    return ","


def read_csv_file(path: str) -> ParsedFile:
    """Open path, read it whole, detect the delimiter, parse rows, validate widths.

    Raises CsvReadError and nothing else — never FileNotFoundError,
    IsADirectoryError, PermissionError, any other OSError,
    UnicodeDecodeError or csv.Error.
    """
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            text = f.read()
    except FileNotFoundError:
        raise CsvReadError("file not found")
    except OSError:
        raise CsvReadError("cannot read file")
    except UnicodeDecodeError:
        raise CsvReadError("not valid UTF-8")

    if not text:
        raise CsvReadError(EMPTY_FILE_REASON)

    delimiter = detect_delimiter(text)

    try:
        records = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    except csv.Error:
        raise CsvReadError("cannot read as CSV")

    if not records:
        raise CsvReadError(EMPTY_FILE_REASON)

    header = records[0]
    if len(header) == 0:
        raise CsvReadError(NO_HEADER_REASON)

    rows: list[list[str]] = []
    for record in records[1:]:
        if len(record) == 0:
            continue
        if len(record) != len(header):
            row_number = len(rows)
            raise CsvReadError(
                f"data row {row_number} has {len(record)} fields "
                f"but the header has {len(header)}"
            )
        rows.append(record)

    return ParsedFile(delimiter=delimiter, header=header, rows=rows)
