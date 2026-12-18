"""Read delimited text tables into the canonical Dataset."""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

from .constants import DELIMITERS, X_COLUMN_NAMES


def read_table(path: Path | str) -> Dataset:
    """Read a delimited text table into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_table(text, source_path=str(path))


def parse_table(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse a delimited text table.

    The first row holds the column names. A column named x (or wavenumber,
    wavelength, ...) becomes the X axis, every other numeric column becomes a
    series. A table without a recognisable X column gets a point index axis.
    """
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        raise FormatError("the table is empty", format_name="csv")

    delimiter = _sniff_delimiter(lines[0])
    rows = list(csv.reader(lines, delimiter=delimiter))
    if not rows:
        raise FormatError("the table is empty", format_name="csv")

    header = [cell.strip() for cell in rows[0]]
    body = rows[1:]
    columns: list[list[float]] = []
    for index in range(len(header)):
        values: list[float] = []
        for row in body:
            if index >= len(row):
                raise FormatError(
                    f"row {len(body) + 1} has {len(row)} cells but the header has {len(header)}",
                    format_name="csv",
                )
            cell = row[index].strip()
            if cell == "":
                values.append(float("nan"))
                continue
            try:
                values.append(float(cell))
            except ValueError as exc:
                raise FormatError(
                    f"cannot parse {cell!r} as a number",
                    format_name="csv",
                ) from exc
        columns.append(values)

    x_index = _find_column(header, X_COLUMN_NAMES)
    y_indices = [index for index in range(len(header)) if index != x_index]
    if not y_indices:
        raise FormatError("the table has no data columns", format_name="csv")

    if x_index is None:
        length = min(len(column) for column in columns)
        x = np.arange(length, dtype=np.float64)
        x_unit = None
    else:
        length = min(len(columns[index]) for index in [x_index] + y_indices)
        x = np.asarray(columns[x_index][:length], dtype=np.float64)
        x_unit = header[x_index].strip() or None

    series = [np.asarray(columns[index][:length], dtype=np.float64) for index in y_indices]
    y = series[0] if len(series) == 1 else np.column_stack(series)

    metadata = Metadata()
    metadata["csv.delimiter"] = delimiter
    metadata["csv.columns"] = header

    provenance = Provenance(
        format_name="csv",
        producer="spectra-io",
        source_path=source_path,
        notes=("delimited text table",),
    )

    return Dataset(
        x=Axis(x, unit=x_unit, label="x"),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _sniff_delimiter(line: str) -> str:
    """Pick the delimiter that splits the header into the most cells."""
    best = DELIMITERS[0]
    best_count = 0
    for candidate in DELIMITERS:
        count = len(line.split(candidate))
        if count > best_count:
            best = candidate
            best_count = count
    return best


def _find_column(header: list[str], names: tuple[str, ...]) -> int | None:
    """Find the column that holds the X axis."""
    for index, name in enumerate(header):
        if name.strip().lower() in names:
            return index
    return None
