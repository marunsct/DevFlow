# csvsum-cli: what it is for

Held out since 2026-12-02 (launch plan L2): Measure runs only (`MEASURE=1 loop.sh bench csvsum-cli`), never a source
of fixes until the release candidate is counted.

**What it probes.** Whether the harness builds a command-line program from a customer's prose that names only the
command and one option: file input, a readable summary and a JSON one, statistics that differ by the kind of column
(numbers against text), empty cells left out of the numbers, a delimiter it must detect by itself, quoted commas, and
an error that is a short message with a failing exit, not a traceback.

**Left open on purpose:** the layout of the readable summary, the shape and key names of the JSON, rounding, ties for
the most common value, whether an empty cell counts as a different value, mixed columns. The test data keeps every one
of these out of what is checked.

**How the tests read the product** (`hidden/conftest.py`, the same file in `quality/`): `python -m csvsum` from the
project directory (`bench.json` `module`), with the project and its `src/` importable. The JSON's columns are found
as an object keyed by the header names or an array of objects naming their column, anywhere in the document; each
statistic by the usual spellings of the brief's word (empty/blank/missing, min/smallest, max/largest, sum/total,
mean/average, distinct/unique/different, most common/mode/top); the row count at the shallowest level outside the
columns. The readable summary is held only to naming the columns and showing the numbers and the most common value.

**Not yet proven:** there is no `reference/` (`bench.json` `reference_pending`). Before the first Measure run, write a
small reference and score it to 9/9 and 6/6.
