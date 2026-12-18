"""Deterministic Parquet fixture generator.

Parquet cannot be written with the standard library, so this generator needs
the same pyarrow extra the reader needs and raises
:class:`spectra_io.MissingExtraError` when it is absent.
"""

from __future__ import annotations

import math
from pathlib import Path

from spectra_io import MissingExtraError

EXTRA = "parquet"
DEPENDENCY_PACKAGE = "pyarrow"
DEPENDENCY_HINT = "install spectra-io-parquet[parquet] (pyarrow>=14)"


def _import_pyarrow():
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise MissingExtraError(
            f"the parquet fixture generator needs pyarrow; {DEPENDENCY_HINT}",
            package=DEPENDENCY_PACKAGE,
            extra=EXTRA,
        ) from exc
    return pa, pq


def _axis(points: int) -> list[float]:
    return [400.0 + 10.0 * point for point in range(points)]


def _spectrum(points: int, index: int) -> list[float]:
    axis = _axis(points)
    span = axis[-1] - axis[0] if points > 1 else 1.0
    center = axis[0] + (0.35 + 0.25 * index) * span
    sigma = max(span / 12.0, 1.0)
    return [round(math.exp(-(((x - center) / sigma) ** 2)), 8) for x in axis]


def build_parquet(path: Path | str, *, points: int = 8, series: int = 2) -> Path:
    """Write a Parquet table with a wavelength column and one column per series."""
    pa, pq = _import_pyarrow()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = {"wavelength": pa.array(_axis(points), type=pa.float64())}
    for index in range(series):
        columns[f"sample_{index + 1}"] = pa.array(_spectrum(points, index), type=pa.float64())
    table = pa.table(
        columns,
        metadata={
            b"spectra_io.axis_unit": b"nm",
            b"instrument": b"spectra-io fixtures",
        },
    )
    pq.write_table(table, path)
    return path


def generate_parquet(path: Path | str) -> None:
    """Write a deterministic Parquet fixture."""
    build_parquet(path)
