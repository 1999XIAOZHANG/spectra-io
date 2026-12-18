"""Read Parquet tables as spectra.

Parquet is a general tabular container, so the reader treats one numeric column
as the independent variable and every other numeric column as a spectrum.
pyarrow is an optional dependency and is imported lazily.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, MissingExtraError, Provenance

from .constants import (
    AXIS_NAMES,
    AXIS_UNIT_HINTS,
    DEPENDENCY_HINT,
    DEPENDENCY_PACKAGE,
    EXTRA,
    UNIT_METADATA_KEYS,
)


def read_parquet(path: Path | str) -> Dataset:
    """Read a Parquet file into a Dataset."""
    pa, pq = _import_pyarrow()
    path = Path(path)
    try:
        handle = pq.ParquetFile(path)
        table = handle.read()
        file_metadata = handle.metadata
    except (pa.ArrowException, OSError) as exc:
        raise FormatError(f"could not read Parquet file: {exc}", format_name="parquet") from exc

    columns: dict[str, np.ndarray] = {}
    for name in table.column_names:
        values = _numeric_column(pa, table.column(name))
        if values is not None and values.size and not np.all(np.isnan(values)):
            columns[name] = values
    if not columns:
        raise FormatError("Parquet file contains no numeric columns", format_name="parquet")

    schema_metadata = _schema_metadata(table.schema.metadata)
    axis_name = _axis_column(columns, schema_metadata)
    series = [name for name in columns if name != axis_name]
    if not series:
        raise FormatError(
            "Parquet file needs at least one numeric column besides the axis",
            format_name="parquet",
        )

    length = min(values.size for values in columns.values())
    x = columns[axis_name][:length]
    y_columns = [columns[name][:length] for name in series]
    y = y_columns[0] if len(y_columns) == 1 else np.column_stack(y_columns)
    if x.size > 1 and np.all(np.diff(x) < 0):
        x = x[::-1].copy()
        y = y[::-1].copy()

    metadata = Metadata()
    metadata["parquet.columns"] = sorted(columns)
    metadata["parquet.series_columns"] = series
    metadata["parquet.x_column"] = axis_name
    metadata["parquet.rows"] = int(table.num_rows)
    metadata["parquet.created_by"] = str(file_metadata.created_by or "")
    metadata["parquet.schema_metadata"] = schema_metadata

    unit = _unit_from_text(_unit_metadata(schema_metadata, axis_name))
    provenance = Provenance(
        format_name="parquet",
        producer="Apache Parquet / pyarrow",
        source_path=str(path),
        notes=("Parquet table",),
    )
    return Dataset(
        x=Axis(x, unit=unit, label=axis_name),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _import_pyarrow():
    """Import pyarrow lazily so the default installation stays numpy-only."""
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise MissingExtraError(
            f"Parquet support needs pyarrow; {DEPENDENCY_HINT}",
            package=DEPENDENCY_PACKAGE,
            extra=EXTRA,
        ) from exc
    return pa, pq


def _numeric_column(pa, column: Any) -> np.ndarray | None:
    column_type = column.type
    if not (pa.types.is_integer(column_type) or pa.types.is_floating(column_type)):
        return None
    try:
        values = column.cast(pa.float64()).to_numpy(zero_copy_only=False)
    except (pa.ArrowException, ValueError, TypeError):
        return None
    return np.asarray(values, dtype=np.float64)


def _schema_metadata(metadata: dict[bytes, bytes] | None) -> dict[str, str]:
    if not metadata:
        return {}
    return {
        key.decode("utf-8", errors="replace"): value.decode("utf-8", errors="replace")
        for key, value in metadata.items()
    }


def _axis_column(columns: dict[str, np.ndarray], metadata: dict[str, str]) -> str:
    for name in columns:
        if name.strip().lower() in AXIS_NAMES:
            return name
    for name in columns:
        for key in UNIT_METADATA_KEYS:
            key_name = f"{name}.{key}"
            if key_name in metadata and _unit_from_text(metadata[key_name]) is not None:
                return name
    return next(iter(columns))


def _unit_metadata(metadata: dict[str, str], axis_name: str) -> str | None:
    for key in UNIT_METADATA_KEYS:
        for candidate in (key, f"{axis_name}.{key}"):
            if candidate in metadata:
                return metadata[candidate]
    return None


def _unit_from_text(text: str | None) -> str | None:
    if text is None:
        return None
    lowered = text.strip().lower()
    for fragment, unit in AXIS_UNIT_HINTS.items():
        if fragment in lowered:
            return unit
    return None
