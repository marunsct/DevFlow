# Product Intake — csvsum — command-line CSV summary tool (`python -m csvsum <file>`)
## Users and stakeholders
- The brief's author: the person who receives weekly CSV exports from the web shop and from the supplier and wants to know what is in a file without opening a spreadsheet.
- Downstream scripts the author feeds the `--json` output into (secondary consumer of the same summary).
- Whoever copies the tool to other machines — the constraint that it must run on Python 3 with the standard library only serves this stakeholder.

## Problems and desired outcomes
- Problem: weekly CSV exports from the web shop and from the supplier can only be inspected by opening a spreadsheet. Desired outcome: run `python -m csvsum <file>` and read the summary on the terminal.
- Problem: the author needs a row count and per-column emptiness counts. Desired outcome: number of rows excluding the header line, plus, for every column, how many of its cells are empty.
- Problem: numeric columns need aggregate values. Desired outcome: for a column that holds numbers, the smallest, the largest, the total and the average, leaving the empty cells out.
- Problem: non-numeric columns need a feel for their variety. Desired outcome: for any other column, how many different values it has and which value turns up most often.
- Problem: output must be consumable by other scripts as well as readable by a person. Desired outcome: a readable summary by default; the same summary as JSON under `--json`.
- Problem: the supplier's files separate fields with semicolons. Desired outcome: the tool works the delimiter out by itself.
- Problem: product names contain commas inside quotes, which must not split the column. Desired outcome: quoted commas stay inside the field.
- Problem: a missing or unreadable file currently would surface a Python traceback. Desired outcome: a short error message and a non-zero exit code so scripts notice.

## Core workflows
- Invoke `python -m csvsum <file>` with one file path; the tool reads that file from disk.
- Read the file as CSV with the delimiter determined automatically (comma for the web shop exports, semicolon for the supplier's files), honouring quoted fields so commas inside quotes do not split a column.
- Count the rows of the file, not counting the header line.
- For every column, count how many of its cells are empty.
- For a column that holds numbers: report the smallest, the largest, the total and the average of its non-empty cells.
- For any other column: report how many different values it has and which value turns up most often.
- Print the readable summary to the terminal (default), or the same summary as JSON with `--json`.
- If the file does not exist or cannot be read as CSV: print a short error message and exit with a non-zero exit code — never a Python traceback.

## MVP Candidates
- Command-line entry point `python -m csvsum <file>` taking exactly one file path (the invocation form the brief names).
- Automatic delimiter detection covering comma-separated and semicolon-separated files, with quoted fields preserved.
- Row count excluding the header line.
- Per-column empty-cell counts.
- Numeric-column stats: min, max, total, average over non-empty cells.
- Non-numeric-column stats: count of distinct values and the most frequent value.
- Readable text summary printed by default.
- `--json` flag printing the same summary as JSON.
- Short error message plus non-zero exit code for a missing file or a file that cannot be read as CSV.
- Standard-library-only implementation (Python 3), copyable to other machines.

## Deferred scope
- Any option to force or override the detected delimiter — the brief asks only that the tool work the delimiter out by itself.
- Handling more than one file in a single run, or reading from standard input.
- Output ordering, column layout, rounding and number formatting choices beyond what the brief states (the brief specifies which values are produced, not how they are formatted).
- Percentiles, medians, date/temporal handling, or any statistic beyond those the brief lists.
- Any persistence, configuration file, server, database or network access — the brief describes a single-shot local command over one file.
- Packaging, distribution to other machines beyond 'standard library only', and installer or container artifacts.

## Constraints
- Python 3, standard library only — no third-party dependencies, so the tool can be copied to other machines.
- Invoked exactly as `python -m csvsum <file>`; one file path argument.
- Runs fully offline in this environment: no service, database, broker or network is reachable, and nothing long-running may be started — the tool must be a one-shot command that reads a file from disk.
- Headless environment: no display and no human watching a screen, so the readable-summary output and the `--json` output must both be verifiable by automated checks that pass or fail on their own.
- Delimited by the brief: delimiter is detected automatically, quoted fields are not split on the delimiter inside quotes, empty cells are excluded from the numeric statistics, and failures produce a short message plus a non-zero exit code rather than a traceback.
- Any test fixtures (CSV files) must live in the workspace and be generated or committed, since no external data source is reachable.

## Evidence vs Assumptions
- EVIDENCE (brief): invocation form `python -m csvsum <file>`, Python 3, standard library only, weekly web-shop and supplier CSV exports.
- EVIDENCE (brief): row count excludes the header line; per-column empty-cell counts; min/max/total/average for numeric columns with empty cells left out; distinct-value count and most frequent value for other columns.
- EVIDENCE (brief): readable summary by default, same summary as JSON under `--json`; semicolon-delimited supplier files detected automatically; quoted commas must not split a column; missing/unreadable file yields a short message and non-zero exit code instead of a traceback.
- ASSUMPTION (fills what the brief leaves open): a column 'holds numbers' when its non-empty cells are all interpretable as numbers — the brief does not state the test, and mixed-content columns are treated as non-numeric columns.
- ASSUMPTION: the first line of the file is treated as the header line for both the row count and the column names, since the brief says the row count excludes 'the header line' and asks for a summary 'for every column'.
- ASSUMPTION: 'empty' means a cell with no content; the brief does not say whether whitespace-only cells count as empty.
- ASSUMPTION: a single file path is the only input; the brief shows exactly one `<file>` argument and no other mode.
- NOT ESTABLISHED: no repository evidence exists (only `.gitignore` is present), so nothing about existing code, tests or conventions can be claimed.

## Success measures
- `python -m csvsum <file>` prints a summary for a comma-separated file and for a semicolon-separated file, choosing the delimiter without being told.
- Row count equals the number of data rows, with the header line excluded.
- Empty-cell count reported for every column.
- Numeric columns report the smallest, largest, total and average computed over non-empty cells only.
- Non-numeric columns report the number of distinct values and the most frequent value.
- A field containing a comma inside quotes is not split into two columns.
- `--json` emits the same summary in JSON form, parseable by another script.
- A missing file and a file that cannot be read as CSV each produce a short error message and a non-zero exit code, with no Python traceback.
- The tool imports nothing outside the Python 3 standard library.

## Open questions
- Is the first line of every export always a header line, and is it excluded from the row count? -> assumed: the brief states the row count is 'how many rows the file has, not counting the header line', so the header line is not counted.
- Which columns count as columns that 'hold numbers'? -> assumed: as the brief states it, nothing added.
- What exact non-zero exit code should a missing or unreadable file produce? -> assumed: as the brief states it, nothing added — a non-zero exit code, with no specific value named.
- Does `--json` replace the readable summary or print alongside it? -> assumed: the brief states it 'prints the same summary as JSON instead', so JSON replaces the readable output for that run.
- What counts as an empty cell, and how should whitespace-only cells be treated? -> assumed: as the brief states it, nothing added.

<!-- Generated from this stage's structured response. Editing this file does not change what the pipeline reads. -->
