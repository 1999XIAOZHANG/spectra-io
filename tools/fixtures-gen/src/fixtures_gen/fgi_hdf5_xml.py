"""Deterministic FGI XML + HDF5 pair generator.

The XML sidecar references a sibling ``.h5`` payload. h5py is required, so the
generator raises MissingExtraError (which the conformance suite turns into a
skip) when the extra is absent.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from spectra_io import MissingExtraError

EXTRA = "hdf5"
DEPENDENCY_PACKAGE = "h5py"
DEPENDENCY_HINT = "install spectra-io-fgi-hdf5-xml[hdf5] (h5py>=3.8)"


def _import_h5py():
    try:
        import h5py
    except ImportError as exc:
        raise MissingExtraError(
            f"the FGI fixture generator needs h5py; {DEPENDENCY_HINT}",
            package=DEPENDENCY_PACKAGE,
            extra=EXTRA,
        ) from exc
    return h5py


def build_fgi_pair(
    xml_path: Path | str,
    *,
    points: int = 12,
    series: int = 2,
    descending: bool = False,
) -> Path:
    """Write an XML sidecar and its HDF5 payload; return the XML path."""
    xml_path = Path(xml_path)
    xml_path.parent.mkdir(parents=True, exist_ok=True)
    data_path = xml_path.with_suffix(".h5")
    h5py = _import_h5py()

    axis = np.asarray([400.0 + 5.0 * index for index in range(points)], dtype=np.float64)
    if descending:
        axis = axis[::-1]
    spectra = np.zeros((points, series), dtype=np.float64)
    for index in range(series):
        center = 400.0 + 5.0 * points * (0.35 + 0.25 * index)
        spectra[:, index] = np.exp(-(((axis - center) / 8.0) ** 2))

    with h5py.File(data_path, "w") as handle:
        handle.attrs["title"] = "synthetic FGI measurement"
        handle.attrs["instrument"] = "FGI synthetic"
        wavelength = handle.create_dataset("wavelengths", data=axis)
        wavelength.attrs["units"] = "nm"
        wavelength.attrs["axis"] = "X"
        measurements = handle.create_dataset("spectra", data=spectra)
        measurements.attrs["units"] = "absorbance"
        measurements.attrs["long_name"] = "synthetic absorbance"
        group = handle.create_group("metadata")
        group.attrs["n_points"] = points
        group.attrs["n_series"] = series

    xml = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<FGIMeasurement version="1.0">\n'
        "  <Metadata>\n"
        "    <instrument>FGI synthetic</instrument>\n"
        "    <operator>spectra-io</operator>\n"
        "    <date>2024-01-02</date>\n"
        "    <sample>\n"
        "      <name>fixture</name>\n"
        "    </sample>\n"
        "  </Metadata>\n"
        f'  <DataReference path="{data_path.name}"/>\n'
        "</FGIMeasurement>\n"
    )
    xml_path.write_text(xml, encoding="utf-8")
    return xml_path


def generate_fgi_hdf5_xml(path: Path | str) -> None:
    """Write a deterministic FGI XML + HDF5 pair."""
    build_fgi_pair(path)
