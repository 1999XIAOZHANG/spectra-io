"""Read Excel XLSX workbooks as spectra tables."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from spectra_io import (
    Axis,
    Dataset,
    FormatError,
    Metadata,
    MissingDependencyError,
    Provenance,
)

from .constants import AXIS_HEADERS, DEPENDENCY_HINT


def read_excel(path: Path | str) -> Dataset:
    """Read the active worksheet as an x column plus one or more y columns."""
    try:
        import openpyxl
    except ImportError as exc:
        raise MissingDependencyError(
            f"Excel support needs openpyxl; {DEPENDENCY_HINT}",
            package="openpyxl",
        ) from exc

    path = Path(path)
    try:
        workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:  # openpyxl raises several concrete exception types
        raise FormatError(f"could not open XLSX workbook: {exc}", format_name="excel") from exc

    try:
        sheet = workbook.active
        sheet_name = sheet.title
        rows = list(sheet.iter_rows(values_only=True))
    finally:
        workbook.close()

    rows = [row for row in rows if row is not None and any(value is not None for value in row)]
    if len(rows) < 2:
        raise FormatError(
            "XLSX sheet needs a header and at least one data row", format_name="excel"
        )

    header = _header(rows[0])
    x_index = _axis_index(header)
    y_indices = [index for index in range(len(header)) if index != x_index]
    numeric_rows = []
    for row in rows[1:]:
        values = list(row) + [None] * (len(header) - len(row))
        if values[x_index] is None:
            continue
        numeric_rows.append(values)
    if not numeric_rows:
        raise FormatError("XLSX sheet has no numeric x values", format_name="excel")

    x = np.asarray([float(row[x_index]) for row in numeric_rows], dtype=np.float64)
    columns = []
    column_names = []
    for index in y_indices:
        values = []
        for row in numeric_rows:
            value = row[index]
            try:
                values.append(float(value))
            except (TypeError, ValueError):
                values.append(np.nan)
        if np.all(np.isnan(values)):
            continue
        columns.append(np.asarray(values, dtype=np.float64))
        column_names.append(header[index])
    if not columns:
        raise FormatError("XLSX sheet has no numeric y columns", format_name="excel")

    y = columns[0] if len(columns) == 1 else np.column_stack(columns)
    metadata = Metadata()
    metadata["excel.sheet"] = sheet_name
    metadata["excel.columns"] = column_names
    metadata["excel.rows"] = len(numeric_rows)
    unit = _unit(header[x_index])
    provenance = Provenance(
        format_name="excel",
        producer="Microsoft Excel / openpyxl",
        source_path=str(path),
        notes=("XLSX table",),
    )
    return Dataset(
        x=Axis(x, unit=unit, label=header[x_index]),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _header(row: tuple) -> list[str]:
    values = [
        str(value).strip() if value is not None else f"column{index}"
        for index, value in enumerate(row)
    ]
    return values


def _axis_index(header: list[str]) -> int:
    for index, name in enumerate(header):
        if name.strip().lower() in AXIS_HEADERS:
            return index
    return 0


def _unit(name: str) -> str | None:
    lowered = name.strip().lower()
    if lowered in {"nm", "wavelength", "wavelengths", "lambda"}:
        return "nm"
    if lowered in {"cm-1", "wavenumber", "wavenumbers"}:
        return "cm-1"
    return None
