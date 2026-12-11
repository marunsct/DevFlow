"""csvsum — command-line CSV summary tool (`python -m csvsum <file>`)."""

__version__ = "1.0.0"

from csvsum.cli import main
from csvsum.reader import CsvReadError, read_csv_file
from csvsum.summary import build_summary, Summary, ColumnSummary
