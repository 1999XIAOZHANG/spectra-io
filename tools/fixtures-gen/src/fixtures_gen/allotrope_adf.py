"""Deterministic Allotrope Data Format (ADF) fixture generator.

The fixture follows the documented ADF layout: four required top-level groups
and data cubes with ``measures`` and ``scales`` subgroups. h5py is required, so
a missing extra becomes a skip in the conformance suite.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from spectra_io import MissingExtraError

EXTRA = "hdf5"
DEPENDENCY_PACKAGE = "h5py"
DEPENDENCY_HINT = "install spectra-io-allotrope-adf[hdf5] (h5py>=3.8)"


def _import_h5py():
    try:
        import h5py
    except ImportError as exc:
        raise MissingExtraError(
            f"the ADF fixture generator needs h5py; {DEPENDENCY_HINT}",
            package=DEPENDENCY_PACKAGE,
            extra=EXTRA,
        ) from exc
    return h5py


def build_adf(path: Path | str, *, points: int = 12, series: int = 2) -> Path:
    """Write an ADF document with a 2-D and a 1-D data cube."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    h5py = _import_h5py()

    axis = np.asarray([400.0 + 5.0 * index for index in range(points)], dtype=np.float64)
    spectra = np.zeros((points, series), dtype=np.float64)
    for index in range(series):
        center = 400.0 + 5.0 * points * (0.35 + 0.25 * index)
        spectra[:, index] = np.exp(-(((axis - center) / 8.0) ** 2))
    seconds = np.asarray([0.5 * index for index in range(points)], dtype=np.float64)
    intensity = np.exp(-(((seconds - seconds.mean()) / 2.0) ** 2))

    with h5py.File(path, "w") as handle:
        handle.attrs["file-version"] = "1.0"
        handle.attrs["adf-version"] = "1.0"
        cubes = handle.create_group("data-cubes")
        description = handle.create_group("data-description")
        description.attrs["triples"] = 0
        handle.create_group("data-package")
        handle.create_group("named-graphs")

        first = cubes.create_group("cube-absorbance")
        first.attrs["title"] = "synthetic absorbance cube"
        measures = first.create_group("measures")
        measure = measures.create_dataset("absorbance", data=spectra)
        measure.attrs["unit"] = "absorbance"
        measure.attrs["label"] = "Absorbance"
        scales = first.create_group("scales")
        wavelength = scales.create_dataset("wavelength", data=axis)
        wavelength.attrs["unit"] = "nm"

        second = cubes.create_group("cube-intensity")
        second.attrs["title"] = "synthetic intensity cube"
        measures = second.create_group("measures")
        measure = measures.create_dataset("intensity", data=intensity)
        measure.attrs["unit"] = "counts"
        scales = second.create_group("scales")
        time = scales.create_dataset("seconds", data=seconds)
        time.attrs["unit"] = "s"

    return path


def generate_allotrope_adf(path: Path | str) -> None:
    """Write a deterministic ADF fixture."""
    build_adf(path)
