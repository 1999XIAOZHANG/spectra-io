"""Deterministic MATLAB MAT v5, MAT v7.3 and RData fixture generators."""

from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path

import numpy as np
from spectra_io import MissingExtraError

HDF5_EXTRA = "hdf5"
HDF5_DEPENDENCY_PACKAGE = "h5py"
HDF5_DEPENDENCY_HINT = "install spectra-io-matlab[hdf5] (h5py>=3.8)"


def _import_h5py():
    try:
        import h5py
    except ImportError as exc:
        raise MissingExtraError(
            f"the matlab MAT v7.3 fixture generator needs h5py; {HDF5_DEPENDENCY_HINT}",
            package=HDF5_DEPENDENCY_PACKAGE,
            extra=HDF5_EXTRA,
        ) from exc
    return h5py


def _spectrum(index: int, points: int) -> list[float]:
    values = []
    for point in range(points):
        x = 400.0 + 10.0 * point
        peak = math.exp(-(((x - (700.0 + 80.0 * index)) / 90.0) ** 2))
        values.append(round(peak * (index + 1), 8))
    return values


def _axis(points: int) -> list[float]:
    return [400.0 + 10.0 * point for point in range(points)]


def _mat_element(data_type: int, payload: bytes) -> bytes:
    padding = (8 - len(payload) % 8) % 8
    return struct.pack("<II", data_type, len(payload)) + payload + b"\x00" * padding


def _mat_matrix(name: str, rows: int, columns: int, values: list[float]) -> bytes:
    flags = _mat_element(6, struct.pack("<II", 6, 0))
    dimensions = _mat_element(5, struct.pack("<ii", rows, columns))
    name_element = _mat_element(1, name.encode("latin-1"))
    data = _mat_element(9, struct.pack(f"<{len(values)}d", *values))
    return _mat_element(14, flags + dimensions + name_element + data)


def _mat_header(version: int = 0x0100) -> bytes:
    return (
        b"MATLAB 5.0 MAT-file, Platform: synthetic, Created by spectra-io".ljust(116, b" ")
        + b"\x00" * 8
        + struct.pack("<H", version)
        + b"IM"
    )


def build_mat(*, points: int = 8, series: int = 2) -> bytes:
    """Build a MAT v5 file with one axis vector and one spectra matrix."""
    header = _mat_header()
    axis = _mat_matrix("wavelength", points, 1, _axis(points))
    spectra_values: list[float] = []
    for series_index in range(series):
        spectra_values.extend(_spectrum(series_index, points))
    spectra = _mat_matrix("spectra", points, series, spectra_values)
    return header + axis + spectra


def build_mat_v7(*, points: int = 8, series: int = 2) -> bytes:
    """Build a MAT v7 file whose matrices use miCOMPRESSED elements."""
    header = _mat_header(0x0100)
    axis = _mat_matrix("wavelength", points, 1, _axis(points))
    spectra_values: list[float] = []
    for series_index in range(series):
        spectra_values.extend(_spectrum(series_index, points))
    spectra = _mat_matrix("spectra", points, series, spectra_values)
    return header + _mat_compressed(axis) + _mat_compressed(spectra)


def _mat_compressed(payload: bytes) -> bytes:
    """Wrap a matrix in miCOMPRESSED, counting the zero padding in the size."""
    compressed = zlib.compress(payload)
    padding = (-len(compressed)) % 8
    return struct.pack("<II", 15, len(compressed) + padding) + compressed + b"\x00" * padding


def _r_int(value: int) -> bytes:
    return struct.pack(">i", value)


def _r_double(value: float) -> bytes:
    return struct.pack(">d", value)


def _r_charsxp(text: str) -> bytes:
    encoded = text.encode("utf-8")
    return _r_int(9) + _r_int(len(encoded)) + encoded


def _r_int_vector(values: list[int]) -> bytes:
    return _r_int(13) + _r_int(len(values)) + b"".join(_r_int(value) for value in values)


def _r_real(values: list[float], attributes: bytes = b"") -> bytes:
    flags = 14 | ((1 << 9) if attributes else 0)
    return (
        _r_int(flags)
        + _r_int(len(values))
        + b"".join(_r_double(value) for value in values)
        + attributes
    )


def _r_pairlist(items: list[tuple[str, bytes]]) -> bytes:
    out = bytearray()
    for name, value in items:
        out += _r_int(2 | (1 << 10))
        out += _r_charsxp(name)
        out += value
    out += _r_int(254)
    return bytes(out)


def build_rdata(*, points: int = 8, series: int = 2) -> bytes:
    """Build an RData file with numeric vectors and a matrix."""
    values: list[float] = []
    for series_index in range(series):
        values.extend(_spectrum(series_index, points))
    dim = _r_pairlist([("dim", _r_int_vector([points, series]))])
    matrix = _r_real(values, dim)
    root = _r_pairlist(
        [
            ("wavelength", _r_real(_axis(points))),
            ("spectra", matrix),
        ]
    )
    # R's save() writes the serialization version, writer version and minimum
    # reader version as three big-endian integers after the magic bytes.
    versions = struct.pack(">iii", 2, 0x040301, 0x030500)  # 2, R 4.3.1, min 3.5.0
    return b"RDX2\nX\n" + versions + root


def build_mat_v73(path: Path | str, *, points: int = 8, series: int = 2) -> Path:
    """Write a MAT v7.3 file: HDF5 with the MATLAB dimension order reversed."""
    h5py = _import_h5py()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with h5py.File(path, "w") as handle:
        handle.attrs["MATLAB_platform"] = "synthetic"
        axis = handle.create_dataset("wavelength", data=np.asarray(_axis(points)))
        axis.attrs["MATLAB_class"] = "double"
        rows = np.asarray([_spectrum(index, points) for index in range(series)])
        spectra = handle.create_dataset("spectra", data=rows)
        spectra.attrs["MATLAB_class"] = "double"
        note = handle.create_dataset(
            "note", data=np.asarray([ord(char) for char in "synthetic"], dtype=np.uint16)
        )
        note.attrs["MATLAB_class"] = "char"
    return path


def generate_matlab(path: Path | str) -> None:
    """Write a deterministic MAT fixture."""
    Path(path).write_bytes(build_mat())
