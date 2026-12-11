# Sprint Plan

## Sprints

### Sprint 1: Deliver csvsum — command-line CSV summary tool (`python -m csvsum <file>`) as the brief and the specification describe it: every acceptance criterion

**User value:** Every criterion the brief sets passes in one release.

**Makes these acceptance criteria pass:** AC-1, AC-2, AC-3, AC-4, AC-5, AC-6, AC-7, AC-8, AC-9

**Builds this adopted specialist advice:** UX-1, UX-2, UX-3, UX-4, UX-5, UX-6, UX-7, UX-8, UX-9, UX-10

**In scope:**
- `csvsum-project/csvsum/__init__.py` - package marker and the public API surface. SETUP-OWNED (the harness writes it at build start; the product fills it). Purpose: make `import csvsum` work and expose the names a caller or test needs without reaching into submodules. Exports: `__version__` (str, `"1.0.0"`), and re-exports `main` (from `csvsum.cli`), `read_csv_file` and `CsvReadError` (from `csvsum.reader`), `build_summary`, `Summary`, `ColumnSummary` (from `csvsum.summary`). Imports from: `csvsum.cli`, `csvsum.reader`, `csvsum.summary`. Contains no executable statement other than the imports and the assignments; importing it must not open a file, print or read argv.
- `csvsum-project/csvsum/__main__.py` - the process entry point that makes `python -m csvsum <file>` work. SETUP-OWNED (filled by the product). Exports nothing. Body: `import sys`, `from csvsum.cli import main`, and `if __name__ == "__main__": sys.exit(main(sys.argv[1:]))`. The `if __name__ == "__main__"` guard means importing `csvsum.__main__` runs nothing. Imports from: `csvsum.cli`.
- `csvsum-project/csvsum/cli.py` - the wiring layer and the only module that touches the process. Exports: `build_parser() -> argparse.ArgumentParser`, `run(argv: list[str]) -> int`, `main(argv: list[str] | None = None) -> int`, and the module constants `PROGRAM = "csvsum"` and `EPILOG`. `EPILOG` is the literal string `"Notes: a column counts as numeric when every non-empty cell is a finite number; when several values tie for most frequent, the value that appears first in the file is reported."`. `build_parser()` builds an `argparse.ArgumentParser(prog="csvsum", description="Summarize a CSV file: row count, empty cells and per-column statistics.", epilog=EPILOG)` with exactly one positional argument `file` (metavar `FILE`, `help="path to the CSV file to summarize"`) and one flag `--json` (`action="store_true"`, `help="print the summary as JSON instead of the readable text"`); argparse re-wraps the epilog as one paragraph, which is why the `--help` acceptance check compares whitespace-normalised text. `run()` builds the parser, parses, reads with `read_csv_file(args.file)`, summarises with `build_summary(args.file, parsed.delimiter, parsed.header, parsed.rows)`, renders with `render_json(summary)` when `args.json` else `render_text(summary) + "\n"` (the `+ "\n"` belongs to the text branch only - `render_json` already returns its own single trailing newline, so the JSON branch is written unchanged), writes the result with one `sys.stdout.write` call, and on `CsvReadError` uses `str(exc.args[0])` as the reason, on `UnicodeDecodeError` uses `"not valid UTF-8"` and on any other `OSError` uses `"cannot read file"` (both of those mappings are only a belt for exceptions reaching `cli.run` unconverted, because `read_csv_file` already converts every `OSError` subclass and `UnicodeDecodeError`), writing `format_error(reason, args.file)` plus one newline to stderr and returning 1. `main()` delegates to `run()`. Imports from: `argparse`, `sys`, `csvsum.reader` (`CsvReadError`, `read_csv_file`), `csvsum.summary` (`build_summary`), `csvsum.render` (`format_error`, `render_json`, `render_text`).
- `csvsum-project/csvsum/reader.py` - the only module that opens a file. Exports: `CsvReadError(Exception)`, `ParsedFile` (frozen dataclass with fields `delimiter: str`, `header: list[str]`, `rows: list[list[str]]`), `read_csv_file(path: str) -> ParsedFile`, `detect_delimiter(text: str) -> str`, and the module constants `SNIFFER_DELIMITERS = ",;"`, `EMPTY_FILE_REASON = "file contains no characters"` and `NO_HEADER_REASON = "no header line"`. `read_csv_file` opens with `open(path, encoding="utf-8-sig", newline="")`, reads the whole text, raises `CsvReadError(EMPTY_FILE_REASON)` when the text is empty, detects the delimiter, parses with `list(csv.reader(io.StringIO(text), delimiter=delimiter))`, treats record 0 as the header and raises `CsvReadError(NO_HEADER_REASON)` when that first record has zero fields (a file opening with a blank line, or containing only line breaks), then raises `CsvReadError(f"data row {n} has {len(row)} fields but the header has {len(header)}")` for the first record after the header whose length differs (counting `n` from 1 over the data rows, and treating a record with zero fields as a blank line to be skipped, neither counted in `rows` nor contributing a cell), and returns the `ParsedFile`. Every `OSError` subclass - `FileNotFoundError` mapped to `"file not found"`, `IsADirectoryError`, `PermissionError` and any other `OSError` mapped to `"cannot read file"` - and every `UnicodeDecodeError` (mapped to `"not valid UTF-8"`) is converted into `CsvReadError` inside this function, so `IsADirectoryError` never reaches `cli.run` unconverted; `csv.Error` becomes `"cannot read as CSV"`. `detect_delimiter` uses `csv.Sniffer().sniff(text, delimiters=SNIFFER_DELIMITERS)` and on `csv.Error` counts `,` and `;` in the first line, returning the greater count's character or `","` on a tie. Imports: `csv`, `io`, `dataclasses`, `typing`.
- `csvsum-project/csvsum/summary.py` - the pure computation. Imports nothing from the package. Exports: `ColumnSummary` (frozen dataclass: `name: str`, `kind: str`, `empty_cells: int`, `min: float | None`, `max: float | None`, `total: float | None`, `average: float | None`, `distinct: int | None`, `most_frequent: str | None`), `Summary` (frozen dataclass: `file: str`, `delimiter: str`, `rows: int`, `columns: list[ColumnSummary]`), `parse_number(value: str) -> float | None`, `is_numeric_cell(value: str) -> bool`, `summarize_column(name: str, cells: list[str]) -> ColumnSummary`, `build_summary(file: str, delimiter: str, header: list[str], rows: list[list[str]]) -> Summary`, `format_number(value: float) -> str`. Logic: `parse_number` returns `float(value)` when that succeeds and `math.isfinite` holds, else `None`; `summarize_column` counts cells equal to `""` as empty, collects the non-empty cells in file order, and when every one of them parses as a number returns `kind="numeric"` with `min=min(numbers)`, `max=max(numbers)`, `total=math.fsum(numbers)`, `average=math.fsum(numbers)/len(numbers)` and `distinct`/`most_frequent` `None`; when there are no non-empty cells it returns `kind="numeric"` with `min`, `max`, `total`, `average`, `distinct` AND `most_frequent` all `None` - `distinct` is `None` for an all-empty column, never `0`, and the renderer alone decides to print `no values`/`null`; otherwise it returns `kind="text"` with `distinct=len(set(non_empty))` and `most_frequent` the value with the highest count, ties going to the value whose first appearance is earliest in the file, and the four numeric fields `None`. `format_number` is used by `render.py` for the text output only and is not applied to the JSON payload. Imports: `math`, `dataclasses`, `typing`.
- `csvsum-project/csvsum/render.py` - the two text projections of a `Summary`, and the one error line. Pure: takes a `Summary` (or a reason string and a path) and returns a string; prints nothing. Exports: `ERROR_PREFIX = "csvsum: error: "`, `format_error(reason: str, path: str) -> str`, `render_text(summary: Summary) -> str`, `build_json_payload(summary: Summary) -> dict`, `render_json(summary: Summary) -> str`. `render_text` produces exactly these lines joined by `"\n"` and with NO trailing newline (`cli.run` appends exactly one `"\n"` in the text branch and nothing in the JSON branch): `File: <summary.file>`, `Delimiter: <summary.delimiter>`, `Rows: <summary.rows>`, an empty line, then one block per column joined by empty lines. A block is `Column: <name>`, `Empty cells: <empty_cells>`, then for `kind == "numeric"` the lines `Smallest: <min>`, `Largest: <max>`, `Total: <total>`, `Average: <average>`, or for `kind == "text"` the lines `Distinct values: <distinct>`, `Most frequent value: <most_frequent>`; any `None` statistic renders as the literal `no values`, and numbers render through `format_number`. `build_json_payload` builds the dict in the documented key order, emitting numbers as native JSON numbers in their float form: `min`, `max`, `total` and `average` are passed to `json.dumps` as floats or `None` and are NOT converted to `int`, so a total of 6.0 serialises as `6.0`; `empty_cells` and `distinct` are plain `int`s; `most_frequent` is a string or `None`. `render_json` returns `json.dumps(payload, indent=2, ensure_ascii=True)` + `"\n"`, so the returned string already ends with exactly one newline and `cli.run` writes it unchanged. Imports from: `csvsum.summary` (`Summary`, `ColumnSummary`, `format_number`), `json`.
- `csvsum-project/README.md` - the shipped documentation, beside the code it describes. Contents, in order: the one-line description; the exact invocation `python -m csvsum <file>` and the `--json` form; what the summary contains; the delimiter rule (detected automatically between `,` and `;`, quoted fields never split); the empty-cell rule (a cell is empty when it has no characters at all, so a whitespace-only cell is a value, and a whitespace-only cell in an otherwise numeric column makes that column a text column); the numeric-column rule (every non-empty cell must be a finite number, so `nan` and `inf` make the column a text column; an all-empty column is numeric with no values reported); the most-frequent tie rule (the value that appears first in the file wins), which is also the wording carried in the `--help` epilog; the row-count rule (the header line is excluded, and blank lines are skipped, so `Rows` counts non-blank data records rather than physical lines); the ragged-row rule (a data row whose field count differs from the header's is an error, because silently dropping or padding cells would misreport the counts the tool exists to report); the error form and exit codes (one line on stderr, exit 1, argparse usage errors exit 2); the JSON key list and the note that numbers are emitted as native JSON numbers; and the note that the tool imports only the Python 3 standard library and runs by copying the `csvsum/` directory. No build, install or run instructions beyond the invocation.
- `csvsum-project/tests/` - unit tests, `test_*.py` files, run by `.venv/bin/python -m pytest tests -q --junitxml=test-results/unit.xml`. Files: `test_summary.py` (pure statistics: numeric detection including `nan`/`inf`/whitespace and the `float()`-accepted forms `" 5 "`, `"+5"`, `"1_0"`, `"infinity"`, empty counting, min/max/total/average, distinct, most-frequent tie, all-empty column with `distinct` None, duplicate header names, rectangular input), `test_render.py` (readable text lines and JSON payload shapes, `format_number` output in text, JSON numbers kept as floats - a total of 6.0 serialises as `6.0`, `null` for absent statistics including `distinct` on an all-empty column, key order, one trailing newline in `render_json`), `test_reader.py` (delimiter detection on comma and semicolon text, quoted commas not splitting a field, the counting fallback). Unit tests import from `csvsum.summary`, `csvsum.render` and `csvsum.reader.detect_delimiter`; they never open a file and never call `main`.
- `csvsum-project/acceptance/` - acceptance tests, `test_*.py`, run as real processes by `.venv/bin/python -m pytest acceptance -q --confcutdir=acceptance --junitxml=test-results/acceptance.xml`. Files: `test_cli.py` (every command-level behaviour: comma file, semicolon file, quoted comma, `--json` parseability and exact key set, header-only file, empty file, file whose first record is blank, missing file, directory path, undecodable bytes, ragged file, single-column file with an interior blank line, duplicate header names, zero and multiple file arguments, exit codes, no `Traceback` text on stderr, `--help` carrying the epilog notes). Fixtures are written into pytest's `tmp_path` by the test itself, so no fixture data is committed and each test owns its own file. The tests run the command with `cwd` set to `csvsum-project/` so the exact invocation `python -m csvsum <file>` resolves the package.
- `csvsum-project/pytest.ini`, `csvsum-project/pyproject.toml`, `csvsum-project/requirements.txt`, `csvsum-project/requirements-dev.txt`, `csvsum-project/acceptance/conftest.py` - SETUP-OWNED, listed so no product step tries to create or edit them. They provide the pytest configuration, the dependency declarations (pytest as a test-only dependency) and the acceptance-suite fixture. The product's runtime needs nothing from them: the product imports only the standard library.
- `python -m csvsum <file>` prints a summary for a comma-separated file and for a semicolon-separated file, choosing the delimiter without being told.
- Row count equals the number of data rows, with the header line excluded.
- Empty-cell count reported for every column.
- Numeric columns report the smallest, largest, total and average computed over non-empty cells only.
- Non-numeric columns report the number of distinct values and the most frequent value.
- A field containing a comma inside quotes is not split into two columns.
- `--json` emits the same summary in JSON form, parseable by another script.
- A missing file and a file that cannot be read as CSV each produce a short error message and a non-zero exit code, with no Python traceback.
- The tool imports nothing outside the Python 3 standard library.
- Command-line entry point `python -m csvsum <file>` taking exactly one file path (the invocation form the brief names). (an MVP feature the product intake selected)
- Automatic delimiter detection covering comma-separated and semicolon-separated files, with quoted fields preserved. (an MVP feature the product intake selected)
- Row count excluding the header line. (an MVP feature the product intake selected)
- Per-column empty-cell counts. (an MVP feature the product intake selected)
- Numeric-column stats: min, max, total, average over non-empty cells. (an MVP feature the product intake selected)
- Non-numeric-column stats: count of distinct values and the most frequent value. (an MVP feature the product intake selected)
- Readable text summary printed by default. (an MVP feature the product intake selected)
- `--json` flag printing the same summary as JSON. (an MVP feature the product intake selected)
- Short error message plus non-zero exit code for a missing file or a file that cannot be read as CSV. (an MVP feature the product intake selected)
- Standard-library-only implementation (Python 3), copyable to other machines. (an MVP feature the product intake selected)

**Out of scope:**
None recorded.

**Dependencies:**
None recorded.

**Acceptance criteria:**
- AC-1: python -m csvsum <file> prints a summary for a comma-separated file and for a semicolon-separated file, choosing the delimiter without being told
- AC-2: Row count equals the number of data rows, with the header line excluded
- AC-3: Empty-cell count reported for every column
- AC-4: Numeric columns report the smallest, largest, total and average computed over non-empty cells only
- AC-5: Non-numeric columns report the number of distinct values and the most frequent value
- AC-6: A field containing a comma inside quotes is not split into two columns
- AC-7: --json emits the same summary in JSON form, parseable by another script
- AC-8: A missing file and a file that cannot be read as CSV each produce a short error message and a non-zero exit code, with no Python traceback
- AC-9: The tool imports nothing outside the Python 3 standard library

**Test strategy:**
- Run the locked acceptance suite, which proves every criterion, and the unit tests.

**Security checks:**
None recorded.

**Documentation work:**
None recorded.

**Risks:**
None recorded.

**Rollback notes:** One sprint: a revert returns the project to its scaffold.

## Open questions
_Not specified._

## Success measure coverage
- 1: Sprint 1
- 2: Sprint 1
- 3: Sprint 1
- 4: Sprint 1
- 5: Sprint 1
- 6: Sprint 1
- 7: Sprint 1
- 8: Sprint 1
- 9: Sprint 1
- 10: Sprint 1
- 11: Sprint 1
- 12: Sprint 1
- 13: Sprint 1
- 14: Sprint 1
- 15: Sprint 1
- 16: Sprint 1
- 17: Sprint 1
- 18: Sprint 1
- 19: Sprint 1

## Adopted specialist advice declined
_Not specified._

<!-- Generated from this stage's structured response. Editing this file does not change what the pipeline reads. -->
