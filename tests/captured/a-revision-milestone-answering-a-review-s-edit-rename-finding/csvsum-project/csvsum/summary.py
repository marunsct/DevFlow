"""Pure computation for csvsum: statistics, data model and formatting."""

import math
import dataclasses
import typing


@dataclasses.dataclass(frozen=True)
class ColumnSummary:
    """Summary for one column."""

    name: str
    kind: str
    empty_cells: int
    min: float | None
    max: float | None
    total: float | None
    average: float | None
    distinct: int | None
    most_frequent: str | None


@dataclasses.dataclass(frozen=True)
class Summary:
    """Complete summary for one file."""

    file: str
    delimiter: str
    rows: int
    columns: list[ColumnSummary]


def parse_number(value: str) -> float | None:
    """Return float(value) if it is finite, else None."""
    try:
        result = float(value)
    except ValueError:
        return None
    if math.isfinite(result):
        return result
    return None


def is_numeric_cell(value: str) -> bool:
    """Return True when value parses as a finite float."""
    try:
        result = float(value)
    except ValueError:
        return False
    return math.isfinite(result)


def summarize_column(name: str, cells: list[str]) -> ColumnSummary:
    """Compute the summary for one column given its header name and cells."""
    empty_cells = sum(1 for cell in cells if cell == "")
    non_empty = [cell for cell in cells if cell != ""]

    if not non_empty:
        return ColumnSummary(
            name=name,
            kind="numeric",
            empty_cells=empty_cells,
            min=None,
            max=None,
            total=None,
            average=None,
            distinct=None,
            most_frequent=None,
        )

    numbers = [parse_number(cell) for cell in non_empty]
    if all(n is not None for n in numbers):
        nums = typing.cast(list[float], numbers)
        total = math.fsum(nums)
        return ColumnSummary(
            name=name,
            kind="numeric",
            empty_cells=empty_cells,
            min=min(nums),
            max=max(nums),
            total=total,
            average=total / len(nums),
            distinct=None,
            most_frequent=None,
        )

    # Text column
    distinct = len(set(non_empty))
    counts: dict[str, int] = {}
    for cell in non_empty:
        counts[cell] = counts.get(cell, 0) + 1
    most_frequent = max(
        counts,
        key=lambda v: (counts[v], -non_empty.index(v)),
    )
    return ColumnSummary(
        name=name,
        kind="text",
        empty_cells=empty_cells,
        min=None,
        max=None,
        total=None,
        average=None,
        distinct=distinct,
        most_frequent=most_frequent,
    )


def build_summary(
    file: str,
    delimiter: str,
    header: list[str],
    rows: list[list[str]],
) -> Summary:
    """Build the full summary from parsed file content."""
    columns = []
    for i, col_name in enumerate(header):
        cells = [row[i] for row in rows]
        columns.append(summarize_column(col_name, cells))
    return Summary(
        file=file,
        delimiter=delimiter,
        rows=len(rows),
        columns=columns,
    )


def format_number(value: float) -> str:
    """Format a finite number for display."""
    if value.is_integer():
        return str(int(value))
    return repr(value)
