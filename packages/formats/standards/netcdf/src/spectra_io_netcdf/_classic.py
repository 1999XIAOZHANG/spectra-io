"""Parse NetCDF classic files (CDF-1, CDF-2, CDF-5) with the standard library.

The layout follows the published NetCDF classic format specification:

    magic           "CDF" + version byte
    numrecs         NON_NEG
    dim_list        ABSENT | NC_DIMENSION nelems [name NON_NEG]*
    gatt_list       ABSENT | NC_ATTRIBUTE nelems [attr]*
    var_list        ABSENT | NC_VARIABLE nelems [var]*

    attr            name nc_type nelems [values]    (padded to 4 bytes)
    var             name nelems [dimid]* vatt_list nc_type vsize begin

CDF-1 stores ``begin`` as 4 bytes, CDF-2 as 8 bytes and CDF-5 widens every
NON_NEG field (including ``begin``) to 8 bytes. All values are big-endian.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
from spectra_io import FormatError

from .constants import (
    CDF_MAGIC,
    FILL_ATTRIBUTES,
    NC_ATTRIBUTE,
    NC_CHAR,
    NC_DIMENSION,
    NC_UNLIMITED,
    NC_VARIABLE,
    STREAMING,
    TYPE_INFO,
    VERSION_NAMES,
)


@dataclass(frozen=True)
class Dimension:
    """One dimension. ``size`` is 0 for the unlimited dimension."""

    name: str
    size: int
    unlimited: bool


@dataclass(frozen=True)
class Variable:
    """One variable header."""

    name: str
    dims: tuple[int, ...]
    type_code: int
    vsize: int
    begin: int
    attributes: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ClassicFile:
    """A parsed classic NetCDF file."""

    version: int
    numrecs: int
    dimensions: tuple[Dimension, ...]
    attributes: dict[str, Any]
    variables: tuple[Variable, ...]
    numeric: dict[str, np.ndarray]
    text: dict[str, str]

    @property
    def version_name(self) -> str:
        return VERSION_NAMES.get(self.version, f"version {self.version}")

    def dimension_names(self, variable: Variable) -> tuple[str, ...]:
        return tuple(self.dimensions[index].name for index in variable.dims)


def _padding(count: int) -> int:
    return (-count) % 4


class _Header:
    """A cursor over the header bytes."""

    def __init__(self, buffer: bytes, version: int) -> None:
        self.buffer = buffer
        self.version = version
        self.position = 4

    def take(self, count: int) -> bytes:
        end = self.position + count
        if count < 0 or end > len(self.buffer):
            raise FormatError(
                "truncated NetCDF header",
                offset=self.position,
                format_name="netcdf",
            )
        chunk = self.buffer[self.position : end]
        self.position = end
        return chunk

    def u32(self) -> int:
        return int.from_bytes(self.take(4), "big")

    def u64(self) -> int:
        return int.from_bytes(self.take(8), "big")

    def non_neg(self) -> int:
        return self.u64() if self.version == 5 else self.u32()

    def name(self) -> str:
        length = self.non_neg()
        text = self.take(length).decode("utf-8", errors="replace")
        self.take(_padding(length))
        return text

    def tag_list(self, tag: int, parse_entry) -> list:
        marker = self.u32()
        if marker == 0:
            # ABSENT is two zero words.
            if self.u32() != 0:
                raise FormatError("malformed NetCDF list marker", format_name="netcdf")
            return []
        if marker != tag:
            raise FormatError(
                f"expected NetCDF tag {tag}, found {marker}",
                offset=self.position - 4,
                format_name="netcdf",
            )
        count = self.non_neg()
        return [parse_entry() for _ in range(count)]

    def dimension(self) -> Dimension:
        name = self.name()
        size = self.non_neg()
        return Dimension(name=name, size=size, unlimited=size == NC_UNLIMITED)

    def attribute(self) -> tuple[str, Any]:
        name = self.name()
        type_code = self.u32()
        count = self.non_neg()
        if type_code not in TYPE_INFO:
            raise FormatError(
                f"unsupported NetCDF attribute type {type_code}", format_name="netcdf"
            )
        dtype, width = TYPE_INFO[type_code]
        raw = self.take(count * width)
        self.take(_padding(count * width))
        if type_code == NC_CHAR:
            return name, raw.decode("utf-8", errors="replace")
        values = np.frombuffer(raw, dtype=dtype, count=count)
        return name, values.astype(np.float64) if values.dtype.kind in "fiu" else values

    def attributes(self) -> dict[str, Any]:
        return dict(self.tag_list(NC_ATTRIBUTE, self.attribute))

    def variable(self) -> Variable:
        name = self.name()
        ndims = self.non_neg()
        dims = tuple(self.non_neg() for _ in range(ndims))
        attributes = self.attributes()
        type_code = self.u32()
        vsize = self.non_neg()
        begin = self.u32() if self.version == 1 else self.u64()
        return Variable(
            name=name,
            dims=dims,
            type_code=type_code,
            vsize=vsize,
            begin=begin,
            attributes=attributes,
        )


def read_classic(buffer: bytes) -> ClassicFile:
    """Parse a classic NetCDF file and read every variable."""
    if len(buffer) < 8 or not buffer.startswith(CDF_MAGIC):
        raise FormatError("the file is not a classic NetCDF file", format_name="netcdf")

    version = buffer[3]
    if version not in VERSION_NAMES:
        raise FormatError(
            f"unsupported NetCDF classic version byte {version}", format_name="netcdf"
        )

    header = _Header(buffer, version)
    numrecs = header.non_neg()
    dimensions = tuple(header.tag_list(NC_DIMENSION, header.dimension))
    attributes = header.attributes()
    variables = tuple(header.tag_list(NC_VARIABLE, header.variable))

    if not variables:
        raise FormatError("NetCDF file contains no variables", format_name="netcdf")

    records = _record_count(buffer, variables, dimensions, numrecs)
    numeric: dict[str, np.ndarray] = {}
    text: dict[str, str] = {}
    for variable in variables:
        if variable.type_code == NC_CHAR:
            text[variable.name] = _read_text(buffer, variable, dimensions, records)
        else:
            numeric[variable.name] = _read_numeric(buffer, variable, dimensions, records)

    return ClassicFile(
        version=version,
        numrecs=records,
        dimensions=dimensions,
        attributes=attributes,
        variables=variables,
        numeric=numeric,
        text=text,
    )


def _record_variables(variables: tuple[Variable, ...], dimensions: tuple[Dimension, ...]):
    return [
        variable
        for variable in variables
        if variable.dims and dimensions[variable.dims[0]].unlimited
    ]


def _record_count(
    buffer: bytes,
    variables: tuple[Variable, ...],
    dimensions: tuple[Dimension, ...],
    numrecs: int,
) -> int:
    """Resolve the record count, including streaming writers."""
    if numrecs != STREAMING:
        return numrecs
    candidates = [
        variable for variable in _record_variables(variables, dimensions) if variable.vsize
    ]
    if not candidates:
        return 0
    first = min(candidates, key=lambda variable: variable.begin)
    return max(0, (len(buffer) - first.begin) // first.vsize)


def _shape(
    variable: Variable,
    dimensions: tuple[Dimension, ...],
    records: int,
) -> tuple[int, ...] | None:
    dims = [dimensions[index] for index in variable.dims]
    if not dims:
        return None
    if dims[0].unlimited:
        return (records, *(dimension.size for dimension in dims[1:]))
    return tuple(dimension.size for dimension in dims)


def _fill_value(variable: Variable) -> float | None:
    for name in FILL_ATTRIBUTES:
        if name in variable.attributes:
            values = np.asarray(variable.attributes[name], dtype=np.float64).ravel()
            if values.size:
                return float(values[0])
    return None


def _read_numeric(
    buffer: bytes,
    variable: Variable,
    dimensions: tuple[Dimension, ...],
    records: int,
) -> np.ndarray:
    if variable.type_code not in TYPE_INFO:
        raise FormatError(
            f"unsupported NetCDF type {variable.type_code} for variable {variable.name!r}",
            format_name="netcdf",
        )
    dtype, width = TYPE_INFO[variable.type_code]
    shape = _shape(variable, dimensions, records)
    if shape is None:
        _require(buffer, variable.begin, width, variable.name)
        raw = buffer[variable.begin : variable.begin + width]
        values = np.frombuffer(raw, dtype=dtype, count=1).astype(np.float64)
        return values.reshape(())

    count = int(np.prod(shape))
    is_record = bool(variable.dims) and dimensions[variable.dims[0]].unlimited
    if is_record:
        per_record = int(np.prod(shape[1:]))
        chunks = []
        for index in range(shape[0]):
            start = variable.begin + index * variable.vsize
            _require(buffer, start, per_record * width, variable.name)
            raw = buffer[start : start + per_record * width]
            chunks.append(np.frombuffer(raw, dtype=dtype, count=per_record))
        flat = np.concatenate(chunks) if chunks else np.empty(0, dtype=dtype)
        values = flat.astype(np.float64).reshape(shape)
    else:
        _require(buffer, variable.begin, count * width, variable.name)
        raw = buffer[variable.begin : variable.begin + count * width]
        values = np.frombuffer(raw, dtype=dtype, count=count).astype(np.float64).reshape(shape)

    fill = _fill_value(variable)
    if fill is not None and values.dtype.kind == "f":
        values = np.where(values == fill, np.nan, values)
    return values


def _read_text(
    buffer: bytes,
    variable: Variable,
    dimensions: tuple[Dimension, ...],
    records: int,
) -> str:
    shape = _shape(variable, dimensions, records)
    if shape is None:
        _require(buffer, variable.begin, variable.vsize, variable.name)
        raw = buffer[variable.begin : variable.begin + variable.vsize]
    else:
        raw = buffer[variable.begin : variable.begin + int(np.prod(shape))]
    return raw.decode("utf-8", errors="replace").rstrip("\x00")


def _require(buffer: bytes, offset: int, count: int, name: str) -> None:
    if count < 0 or offset < 0 or offset + count > len(buffer):
        raise FormatError(
            f"NetCDF variable {name!r} runs past the end of the file",
            offset=offset,
            format_name="netcdf",
        )
