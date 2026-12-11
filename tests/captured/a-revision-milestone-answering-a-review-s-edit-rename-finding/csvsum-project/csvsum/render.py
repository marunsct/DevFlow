"""The two text projections of a Summary, and the one error line."""

import json

from csvsum.summary import Summary, ColumnSummary, format_number


ERROR_PREFIX = "csvsum: error: "


def format_error(reason: str, path: str) -> str:
    """Return the single error line with no trailing newline."""
    return ERROR_PREFIX + reason + " (" + path + ")"


def render_text(summary: Summary) -> str:
    """Return the readable block with NO trailing newline.

    cli.run appends exactly one "\\n" in the text branch.
    """
    lines: list[str] = []
    lines.append(f"File: {summary.file}")
    lines.append(f"Delimiter: {summary.delimiter}")
    lines.append(f"Rows: {summary.rows}")
    lines.append("")

    blocks: list[str] = []
    for col in summary.columns:
        block_lines: list[str] = []
        block_lines.append(f"Column: {col.name}")
        block_lines.append(f"Empty cells: {col.empty_cells}")
        if col.kind == "numeric":
            block_lines.append(f"Smallest: {_fmt_stat(col.min)}")
            block_lines.append(f"Largest: {_fmt_stat(col.max)}")
            block_lines.append(f"Total: {_fmt_stat(col.total)}")
            block_lines.append(f"Average: {_fmt_stat(col.average)}")
        else:
            block_lines.append(f"Distinct values: {_fmt_stat_int(col.distinct)}")
            block_lines.append(
                f"Most frequent value: {col.most_frequent if col.most_frequent is not None else 'no values'}"
            )
        blocks.append("\n".join(block_lines))

    if blocks:
        lines.append("\n\n".join(blocks))

    return "\n".join(lines)


def _fmt_stat(value: float | None) -> str:
    """Format a float statistic for text display, or 'no values' if None."""
    if value is None:
        return "no values"
    return format_number(value)


def _fmt_stat_int(value: int | None) -> str:
    """Format an int statistic for text display, or 'no values' if None."""
    if value is None:
        return "no values"
    return str(value)


def build_json_payload(summary: Summary) -> dict:
    """Build the JSON-serializable dict with documented key order.

    Numbers are passed as native JSON numbers in their float form.
    empty_cells and distinct are plain ints. most_frequent is str or None.
    """
    columns_payload = []
    for col in summary.columns:
        col_dict: dict[str, object] = {
            "name": col.name,
            "kind": col.kind,
            "empty_cells": col.empty_cells,
            "min": col.min,
            "max": col.max,
            "total": col.total,
            "average": col.average,
            "distinct": col.distinct,
            "most_frequent": col.most_frequent,
        }
        columns_payload.append(col_dict)

    return {
        "file": summary.file,
        "delimiter": summary.delimiter,
        "rows": summary.rows,
        "columns": columns_payload,
    }


def render_json(summary: Summary) -> str:
    """Return the JSON document ending with exactly one newline.

    cli.run writes this unchanged (no extra newline appended).
    """
    payload = build_json_payload(summary)
    return json.dumps(payload, indent=2, ensure_ascii=True) + "\n"
