"""Deterministic NetCDF fixture generators.

The classic variants (CDF-1, CDF-2, CDF-5) are written with the standard
library only, which is also how the reader parses them: the generator doubles
as an independent check of the header layout. NetCDF-4 needs h5py and raises
:class:`spectra_io.MissingExtraError` when the extra is absent.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from spectra_io import MissingExtraError

NC_DIMENSION = 10
NC_VARIABLE = 11
NC_ATTRIBUTE = 12

NC_CHAR = 2
NC_DOUBLE = 6

EXTRA = "nc4"
DEPENDENCY_PACKAGE = "h5py"
DEPENDENCY_HINT = "install spectra-io-netcdf[nc4] (h5py>=3.8)"


def _import_h5py():
    try:
        import h5py
    except ImportError as exc:
        raise MissingExtraError(
            f"the netcdf NetCDF-4 fixture generator needs h5py; {DEPENDENCY_HINT}",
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
    rows = []
    for index in range(series):
        center = float(axis[0]) + (0.35 + 0.25 * index) * span
        rows.append([round(float(np.exp(-(((x - center) / sigma) ** 2))), 8) for x in axis])
    return np.asarray(rows, dtype=np.float64)


def _padded(raw: bytes) -> bytes:
    return raw + b"\x00" * ((-len(raw)) % 4)


def _non_neg(value: int, version: int) -> bytes:
    if version == 5:
        return struct.pack(">Q", value)
    return struct.pack(">I", value)


def _begin(value: int, version: int) -> bytes:
    if version == 1:
        return struct.pack(">I", value)
    return struct.pack(">Q", value)


def _name(text: str, version: int) -> bytes:
    raw = text.encode("utf-8")
    return _non_neg(len(raw), version) + _padded(raw)


@dataclass
class _Attribute:
    name: str
    type_code: int
    payload: bytes
    count: int


@dataclass
class _VariableSpec:
    name: str
    dimids: tuple[int, ...]
    type_code: int
    data: np.ndarray
    attributes: list[_Attribute] = field(default_factory=list)
    vsize: int = 0
    begin: int = 0
    record: bool = False


def _char_attribute(name: str, text: str) -> _Attribute:
    payload = text.encode("utf-8")
    return _Attribute(name=name, type_code=NC_CHAR, payload=payload, count=len(payload))


def _double_attribute(name: str, value: float) -> _Attribute:
    return _Attribute(name=name, type_code=NC_DOUBLE, payload=struct.pack(">d", value), count=1)


def _attribute_bytes(attribute: _Attribute, version: int) -> bytes:
    return (
        _name(attribute.name, version)
        + struct.pack(">I", attribute.type_code)
        + _non_neg(attribute.count, version)
        + _padded(attribute.payload)
    )


def _attribute_list(attributes: list[_Attribute], version: int) -> bytes:
    if not attributes:
        return b"\x00" * 8
    return (
        struct.pack(">I", NC_ATTRIBUTE)
        + _non_neg(len(attributes), version)
        + b"".join(_attribute_bytes(attribute, version) for attribute in attributes)
    )


def _dimension_list(dimensions: list[tuple[str, int]], version: int) -> bytes:
    entries = b"".join(_name(name, version) + _non_neg(size, version) for name, size in dimensions)
    return struct.pack(">I", NC_DIMENSION) + _non_neg(len(dimensions), version) + entries


def _variable_list(variables: list[_VariableSpec], version: int) -> bytes:
    entries = b"".join(_variable_bytes(variable, version) for variable in variables)
    return struct.pack(">I", NC_VARIABLE) + _non_neg(len(variables), version) + entries


def _variable_bytes(variable: _VariableSpec, version: int) -> bytes:
    dimids = b"".join(_non_neg(dim, version) for dim in variable.dimids)
    return (
        _name(variable.name, version)
        + _non_neg(len(variable.dimids), version)
        + dimids
        + _attribute_list(variable.attributes, version)
        + struct.pack(">I", variable.type_code)
        + _non_neg(variable.vsize, version)
        + _begin(variable.begin, version)
    )


def build_netcdf_classic(*, version: int = 1, points: int = 8, series: int = 2) -> bytes:
    """Build a classic NetCDF file with a record variable.

    Dimensions: ``wavelength`` (fixed) and ``series`` (unlimited), so the
    ``spectra`` variable is a record variable laid out per record.
    """
    dimensions = [("wavelength", points), ("series", 0)]
    axis = _axis(points)
    spectra = _spectra(points, series)

    wavelength = _VariableSpec(
        name="wavelength",
        dimids=(0,),
        type_code=NC_DOUBLE,
        data=axis,
        attributes=[_char_attribute("units", "nm")],
        vsize=int(axis.nbytes),
    )
    record = _VariableSpec(
        name="spectra",
        dimids=(1, 0),
        type_code=NC_DOUBLE,
        data=spectra,
        attributes=[
            _char_attribute("units", "absorbance"),
            _double_attribute("_FillValue", -9999.0),
        ],
        vsize=int(spectra[0].nbytes),
        record=True,
    )
    variables = [wavelength, record]

    header = _build_header(version, dimensions, series, variables)
    for variable, begin in zip(variables, _resolve_begins(len(header), variables), strict=True):
        variable.begin = begin
    header = _build_header(version, dimensions, series, variables)

    body = bytearray()
    for variable in variables:
        if not variable.record:
            body += _fixed_data(variable)
    for index in range(series):
        for variable in variables:
            if variable.record:
                body += _fixed_data(variable, row=index)
    return header + bytes(body)


def _build_header(
    version: int,
    dimensions: list[tuple[str, int]],
    numrecs: int,
    variables: list[_VariableSpec],
) -> bytes:
    global_attributes = [
        _char_attribute("title", "synthetic NetCDF spectrum"),
        _char_attribute("source", "spectra-io fixtures"),
    ]
    return (
        b"CDF"
        + bytes([version])
        + _non_neg(numrecs, version)
        + _dimension_list(dimensions, version)
        + _attribute_list(global_attributes, version)
        + _variable_list(variables, version)
    )


def _resolve_begins(header_size: int, variables: list[_VariableSpec]) -> list[int]:
    """Lay out fixed variables first, then the interleaved record block."""
    offset = header_size
    begins = [0] * len(variables)
    for index, variable in enumerate(variables):
        if variable.record:
            continue
        begins[index] = offset
        offset += variable.vsize
    record_start = offset
    for index, variable in enumerate(variables):
        if variable.record:
            begins[index] = record_start
    return begins


def _fixed_data(variable: _VariableSpec, *, row: int | None = None) -> bytes:
    values = variable.data if row is None else variable.data[row]
    raw = np.asarray(values, dtype=">f8").tobytes()
    return raw + b"\x00" * ((-len(raw)) % 4)


def build_netcdf_nc4(path: Path | str, *, points: int = 8, series: int = 2) -> Path:
    """Write a NetCDF-4 (HDF5) file with dimension scales and variables."""
    h5py = _import_h5py()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with h5py.File(path, "w") as handle:
        handle.attrs["title"] = "synthetic NetCDF-4 spectrum"
        wavelength = handle.create_dataset("wavelength", data=_axis(points))
        wavelength.make_scale("wavelength")
        wavelength.attrs["units"] = "nm"
        series_axis = handle.create_dataset("series", data=np.arange(series, dtype=np.float64))
        series_axis.make_scale("series")
        spectra = handle.create_dataset("spectra", data=_spectra(points, series).T)
        spectra.dims[0].attach_scale(wavelength)
        spectra.dims[1].attach_scale(series_axis)
        spectra.attrs["units"] = "absorbance"
    return path


def generate_netcdf(path: Path | str) -> None:
    """Write a deterministic NetCDF classic fixture."""
    Path(path).write_bytes(build_netcdf_classic(version=1))
