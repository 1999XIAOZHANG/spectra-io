"""Deterministic generic HDF5 fixture generator.

HDF5 cannot be written with the standard library, so this generator needs the
same h5py extra the reader needs. When the extra is missing it raises
:class:`spectra_io.MissingExtraError` so callers can skip instead of failing.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from spectra_io import MissingExtraError

EXTRA = "hdf5"
DEPENDENCY_PACKAGE = "h5py"
DEPENDENCY_HINT = "install spectra-io-hdf5[hdf5] (h5py>=3.8)"


def _import_h5py():
    try:
        import h5py
    except ImportError as exc:
        raise MissingExtraError(
            f"the hdf5 fixture generator needs h5py; {DEPENDENCY_HINT}",
            package=DEPENDENCY_PACKAGE,
            extra=EXTRA,
        ) from exc
    return h5py


def _axis(points: int) -> np.ndarray:
    return np.asarray([400.0 + 10.0 * point for point in range(points)], dtype=np.float64)


def _spectra(points: int, series: int) -> np.ndarray:
    """One gaussian band per series, always inside the axis range."""
    axis = _axis(points)
    span = float(axis[-1] - axis[0]) if points > 1 else 1.0
    sigma = max(span / 12.0, 1.0)
    columns = []
    for index in range(series):
        center = float(axis[0]) + (0.35 + 0.25 * index) * span
        columns.append([round(math.exp(-(((x - center) / sigma) ** 2)), 8) for x in axis])
    return np.asarray(columns, dtype=np.float64).T


def build_hdf5(path: Path | str, *, points: int = 8, series: int = 2) -> Path:
    """Write an HDF5 file with a wavelength axis, a spectra block and attributes."""
    h5py = _import_h5py()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with h5py.File(path, "w") as handle:
        handle.attrs["title"] = "synthetic HDF5 spectrum"
        handle.attrs["instrument"] = "spectra-io fixtures"
        wavelength = handle.create_dataset("wavelength", data=_axis(points))
        wavelength.attrs["units"] = "nm"
        wavelength.attrs["axis"] = "X"
        spectra = handle.create_dataset("spectra", data=_spectra(points, series))
        spectra.attrs["units"] = "absorbance"
        spectra.attrs["long_name"] = "transmission spectra"
        group = handle.create_group("metadata")
        group.attrs["n_points"] = points
        group.attrs["n_series"] = series
    return path


def generate_hdf5(path: Path | str) -> None:
    """Write a deterministic HDF5 fixture."""
    build_hdf5(path)
