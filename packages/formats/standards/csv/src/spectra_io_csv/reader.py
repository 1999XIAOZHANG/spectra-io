"""Read delimited text tables into the canonical Dataset."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance
from spectra_io.table import (
    column_label,
    has_ambiguous_thousands,
    number_or_none,
    sniff_delimiter,
    split_row,
)

from .constants import X_COLUMN_NAMES

#: Lines that start with one of these markers are comments while the preamble
#: has not ended yet. ``;`` is also a delimiter, so it is only a comment marker
#: before the header or first data row.
COMMENT_PREFIXES = ("#", ";")

#: Prefix used to name the columns of a table without a header row.
HEADERLESS_PREFIX = "column_"


def read_table(path: Path | str) -> Dataset:
    """Read a delimited text table into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    return parse_table(text, source_path=str(path))


def parse_table(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse a delimited text table.

    The header row is optional: the first row is a header only when at least
    one of its cells is not a number. A column named x (or wavenumber,
    wavelength, ...) becomes the X axis, every other numeric column becomes a
    series. A table without a recognisable X column gets a point index axis.

    Leading ``#`` and ``;`` comment lines and blank lines are skipped before
    the header or first data row; the count is kept in ``csv.skipped_lines``.
    """
    if text.startswith("\ufeff"):
        text = text[1:]

    raw_lines = text.splitlines()
    entries, skipped, comments = _skip_preamble(raw_lines)
    if not entries:
        raise FormatError("the table is empty", format_name="csv")

    delimiter = sniff_delimiter([line for _, line in entries])

    first_lineno, first_line = entries[0]
    first_row = split_row(first_line, delimiter, lineno=first_lineno, format_name="csv")
    has_header = _looks_like_header(first_row, delimiter)

    if has_header:
        header = [cell.strip() for cell in first_row]
        body_entries = entries[1:]
        header_lineno = first_lineno
    else:
        width = len(first_row)
        header = [f"{HEADERLESS_PREFIX}{index + 1}" for index in range(width)]
        body_entries = entries
        header_lineno = None

    body: list[tuple[int, list[str]]] = []
    for lineno, line in body_entries:
        stripped = line.strip()
        if not stripped:
            skipped += 1
            continue
        if stripped.startswith("#"):
            skipped += 1
            comments += 1
            continue
        row = split_row(line, delimiter, lineno=lineno, format_name="csv")
        if delimiter == "," and has_ambiguous_thousands(line):
            raise FormatError(
                f"line {lineno}: ambiguous thousands separator in {line.strip()!r}; "
                "quote the field or use another delimiter",
                format_name="csv",
            )
        body.append((lineno, row))

    if not body:
        raise FormatError("the table has no data rows", format_name="csv")

    width = len(header)
    columns: list[list[float]] = [[] for _ in range(width)]
    for lineno, row in body:
        if len(row) != width:
            raise FormatError(
                f"line {lineno}: expected {width} columns but found {len(row)}",
                format_name="csv",
            )
        for index, cell in enumerate(row):
            columns[index].append(_parse_number(cell, delimiter, lineno))

    x_index = _find_column(header, X_COLUMN_NAMES) if has_header else None
    y_indices = [index for index in range(width) if index != x_index]
    if not y_indices:
        raise FormatError("the table has no data columns", format_name="csv")

    if x_index is None:
        length = min(len(column) for column in columns)
        x = np.arange(length, dtype=np.float64)
        x_unit = None
        x_label = "x"
    else:
        length = min(len(columns[index]) for index in [x_index] + y_indices)
        x = np.asarray(columns[x_index][:length], dtype=np.float64)
        x_unit = _column_unit(header[x_index]) or header[x_index].strip() or None
        x_label = _column_name(header[x_index]) or "x"

    series = [np.asarray(columns[index][:length], dtype=np.float64) for index in y_indices]
    y = series[0] if len(series) == 1 else np.column_stack(series)

    metadata = Metadata()
    metadata["csv.delimiter"] = delimiter
    metadata["csv.columns"] = header
    metadata["csv.header"] = has_header
    metadata["csv.skipped_lines"] = skipped
    metadata["csv.comment_lines"] = comments
    metadata["csv.units"] = [_column_unit(name) for name in header]
    if header_lineno is not None:
        metadata["csv.header_line"] = header_lineno

    provenance = Provenance(
        format_name="csv",
        producer="spectra-io",
        source_path=source_path,
        notes=("delimited text table",),
    )

    return Dataset(
        x=Axis(x, unit=x_unit, label=x_label),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _skip_preamble(lines: list[str]) -> tuple[list[tuple[int, str]], int, int]:
    """Drop leading blank and comment lines, keeping 1-based line numbers."""
    skipped = 0
    comments = 0
    start = 0
    while start < len(lines):
        stripped = lines[start].strip()
        if not stripped:
            skipped += 1
            start += 1
            continue
        if stripped.startswith(COMMENT_PREFIXES):
            skipped += 1
            comments += 1
            start += 1
            continue
        break
    return [(index + 1, lines[index]) for index in range(start, len(lines))], skipped, comments


def _looks_like_header(row: list[str], delimiter: str) -> bool:
    """True when at least one non-empty cell is not a number."""
    for cell in row:
        stripped = cell.strip()
        if not stripped:
            continue
        if number_or_none(stripped, delimiter) is None:
            return True
    return False


def _parse_number(cell: str, delimiter: str, lineno: int) -> float:
    """Parse a numeric cell, accepting quoted thousands and decimal commas."""
    text = cell.strip()
    if text == "":
        return float("nan")
    value = number_or_none(text, delimiter)
    if value is not None:
        return value
    raise FormatError(
        f"line {lineno}: cannot parse {cell!r} as a number",
        format_name="csv",
    )


def _column_name(name: str) -> str:
    """The bare column name without its unit suffix."""
    return column_label(name)[0]


def _column_unit(name: str) -> str | None:
    """The unit declared in a column label, if any."""
    return column_label(name)[1]


def _find_column(header: list[str], names: tuple[str, ...]) -> int | None:
    """Find the column that holds the X axis."""
    wanted = {_normalise(name) for name in names}
    for index, name in enumerate(header):
        if _normalise(_column_name(name)) in wanted:
            return index
    return None


def _normalise(name: str) -> str:
    """Case- and separator-insensitive column name."""
    return "".join(char for char in name.lower() if char.isalnum())
