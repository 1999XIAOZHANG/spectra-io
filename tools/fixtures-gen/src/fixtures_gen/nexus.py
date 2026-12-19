"""Deterministic NeXus fixture generator.

NeXus is HDF5, so the generator needs the same optional h5py extra the reader
needs. When the extra is missing it raises :class:`spectra_io.MissingExtraError`
so callers can skip instead of failing.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from spectra_io import MissingExtraError

EXTRA = "hdf5"
DEPENDENCY_PACKAGE = "h5py"
DEPENDENCY_HINT = "install spectra-io-nexus[hdf5] (h5py>=3.8)"


def _import_h5py():
    try:
        import h5py
    except ImportError as exc:
        raise MissingExtraError(
            f"the nexus fixture generator needs h5py; {DEPENDENCY_HINT}",
            package=DEPENDENCY_PACKAGE,
            extra=EXTRA,
        ) from exc
    return h5py


def energy_axis(points: int = 16, *, start: float = 700.0, step: float = 1.0) -> np.ndarray:
    """A deterministic photon-energy axis in eV."""
    return np.asarray([start + step * point for point in range(points)], dtype=np.float64)


def counts(points: int, *, series: int = 1, center: float = 707.0) -> np.ndarray:
    """One gaussian emission band per series, always inside the axis range."""
    axis = energy_axis(points)
    sigma = 2.0
    columns = []
    for index in range(series):
        peak = center + 0.5 * index
        columns.append([round(math.exp(-(((x - peak) / sigma) ** 2)), 8) for x in axis])
    values = np.asarray(columns, dtype=np.float64).T
    return values[:, 0] if series == 1 else values


def _entry(handle, definition: str | None):
    entry = handle.create_group("entry")
    entry.attrs["NX_class"] = "NXentry"
    if definition is not None:
        entry.create_dataset("definition", data=definition)
    instrument = entry.create_group("instrument")
    instrument.attrs["NX_class"] = "NXinstrument"
    instrument.create_dataset("name", data="spectra-io simulator")
    source = entry.create_group("source")
    source.attrs["NX_class"] = "NXsource"
    source.create_dataset("type", data="Synchrotron X-ray")
    monochromator = entry.create_group("monochromator")
    monochromator.attrs["NX_class"] = "NXmonochromator"
    monochromator.create_dataset("energy", data=700.0)
    return entry


def build_nexus(
    path: Path | str,
    *,
    definition: str | None = "NXxas",
    points: int = 16,
    series: int = 1,
    descending: bool = False,
    axis_units: str | None = "eV",
    signal_units: str | None = "counts",
    absolute_axes: bool = False,
    old_signal_flag: bool = False,
) -> Path:
    """Write a synthetic NeXus file with one NXdata group."""
    h5py = _import_h5py()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    axis = energy_axis(points)
    values = counts(points, series=series)
    if descending:
        axis = axis[::-1].copy()
        values = values[::-1].copy()

    with h5py.File(path, "w") as handle:
        entry = _entry(handle, definition)
        data = entry.create_group("data")
        data.attrs["NX_class"] = "NXdata"
        if old_signal_flag:
            data.create_dataset("counts", data=values)
        else:
            data.attrs["signal"] = "counts"
            data.create_dataset("counts", data=values)

        axes = ["energy"]
        if series > 1:
            axes.append("angle")
        data.attrs["axes"] = axes
        energy = data.create_dataset("energy", data=axis)
        if axis_units is not None:
            energy.attrs["units"] = axis_units
        if series > 1:
            angle = data.create_dataset(
                "angle", data=np.linspace(-5.0, 5.0, series, dtype=np.float64)
            )
            angle.attrs["units"] = "degree"
        counts_dataset = data["counts"]
        if signal_units is not None:
            counts_dataset.attrs["units"] = signal_units
        if old_signal_flag:
            counts_dataset.attrs["signal"] = 1
        if absolute_axes:
            data.attrs["axes"] = [f"/entry/data/{name}" for name in axes]
    return path


def build_nexus_2d(path: Path | str, *, points: int = 8, series: int = 3) -> Path:
    """Write an NXmpes-like two-dimensional map (energy x angle)."""
    return build_nexus(path, definition="NXmpes", points=points, series=series)


def build_nexus_descending(path: Path | str, *, points: int = 8, series: int = 2) -> Path:
    """Write an NXxps-like file whose axis is descending (binding energy)."""
    return build_nexus(path, definition="NXxps", points=points, series=series, descending=True)


def build_nexus_missing_units(path: Path | str, *, points: int = 8) -> Path:
    """Write a NeXus file whose axis and signal carry no units."""
    return build_nexus(path, points=points, axis_units=None, signal_units=None)


def build_nexus_without_nxdata(path: Path | str) -> Path:
    """Write an NXentry group without any NXdata child."""
    h5py = _import_h5py()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with h5py.File(path, "w") as handle:
        entry = handle.create_group("entry")
        entry.attrs["NX_class"] = "NXentry"
        entry.create_dataset("definition", data="NXxas")
        entry.create_dataset("title", data="no NXdata here")
    return path


def build_nexus_multiple_entries(path: Path | str, *, points: int = 8) -> Path:
    """Write two NXentry groups, each with one NXdata group."""
    h5py = _import_h5py()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    axis = energy_axis(points)
    values = counts(points, center=705.0)
    with h5py.File(path, "w") as handle:
        for name, definition, offset in (
            ("entry", "NXxas", 0.0),
            ("entry_background", "NXxas", 1.0),
        ):
            entry = handle.create_group(name)
            entry.attrs["NX_class"] = "NXentry"
            entry.create_dataset("definition", data=definition)
            data = entry.create_group("data")
            data.attrs["NX_class"] = "NXdata"
            data.attrs["signal"] = "counts"
            data.attrs["axes"] = ["energy"]
            energy = data.create_dataset("energy", data=axis + offset)
            energy.attrs["units"] = "eV"
            signal = data.create_dataset("counts", data=values + offset)
            signal.attrs["units"] = "counts"
    return path


def generate_nexus(path: Path | str) -> None:
    """Write the deterministic NXxas fixture used by the shared contract suite."""
    build_nexus(path)


__all__ = [
    "build_nexus",
    "build_nexus_2d",
    "build_nexus_descending",
    "build_nexus_missing_units",
    "build_nexus_multiple_entries",
    "build_nexus_without_nxdata",
    "counts",
    "energy_axis",
    "generate_nexus",
]
