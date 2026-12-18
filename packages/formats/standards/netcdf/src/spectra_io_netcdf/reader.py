"""Read NetCDF classic (CDF-1/2/5) and NetCDF-4 files as spectra.

NetCDF classic is parsed by :mod:`spectra_io_netcdf._classic` with the standard
library only. NetCDF-4 is an HDF5 document and is routed to h5py through
:mod:`spectra_io_netcdf._nc4`, which needs the ``nc4`` extra.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

from ._classic import ClassicFile, read_classic
from ._model import NetCDFData, VariableData
from ._nc4 import read_nc4
from .constants import (
    AXIS_NAMES,
    AXIS_UNIT_HINTS,
    CDF_MAGIC,
    HDF5_SIGNATURE,
    HDF5_SIGNATURE_OFFSETS,
    UNIT_ATTRIBUTES,
)


def read_netcdf(path: Path | str) -> Dataset:
    """Read a NetCDF classic or NetCDF-4 file into a Dataset."""
    path = Path(path)
    with open(path, "rb") as handle:
        head = handle.read(512 + len(HDF5_SIGNATURE))
    if head.startswith(CDF_MAGIC):
        parsed = read_classic(path.read_bytes())
        return _build_dataset(_from_classic(parsed), source_path=str(path))
    if _is_hdf5(head):
        return _build_dataset(read_nc4(path), source_path=str(path))
    raise FormatError(
        "the file is neither classic NetCDF nor a NetCDF-4 (HDF5) document",
        format_name="netcdf",
    )


def _is_hdf5(head: bytes) -> bool:
    return any(
        head[offset : offset + len(HDF5_SIGNATURE)] == HDF5_SIGNATURE
        for offset in HDF5_SIGNATURE_OFFSETS
    )


def _from_classic(parsed: ClassicFile) -> NetCDFData:
    """Force the classic reader output into the container-neutral structure."""
    variables = tuple(
        VariableData(
            name=variable.name,
            values=parsed.numeric[variable.name],
            dims=parsed.dimension_names(variable),
            attributes=variable.attributes,
        )
        for variable in parsed.variables
        if variable.name in parsed.numeric
    )

    dimension_axes: dict[str, np.ndarray] = {
        dimension.name: np.arange(dimension.size, dtype=np.float64)
        for dimension in parsed.dimensions
    }
    dimension_units: dict[str, str | None] = dict.fromkeys(dimension_axes)
    coordinates: set[str] = set()
    for variable in parsed.variables:
        coordinate = parsed.numeric.get(variable.name)
        if coordinate is None or variable.name not in dimension_axes:
            continue
        if coordinate.ndim != 1:
            continue
        dimension_axes[variable.name] = coordinate
        dimension_units[variable.name] = _unit_text(variable.attributes)
        coordinates.add(variable.name)

    return NetCDFData(
        container="classic",
        version=parsed.version_name,
        variables=variables,
        dimension_axes=dimension_axes,
        dimension_units=dimension_units,
        attributes=parsed.attributes,
        numrecs=parsed.numrecs,
        coordinate_dimensions=frozenset(coordinates),
    )


def _build_dataset(data: NetCDFData, *, source_path: str) -> Dataset:
    variables = [variable for variable in data.variables if variable.values.size]
    if not variables:
        raise FormatError("NetCDF file contains no usable numeric variables", format_name="netcdf")

    metadata = Metadata()
    metadata["netcdf.container"] = data.container
    metadata["netcdf.version"] = data.version
    metadata["netcdf.dimensions"] = {
        name: int(values.size) for name, values in data.dimension_axes.items()
    }
    metadata["netcdf.variables"] = sorted(variable.name for variable in data.variables)
    metadata["netcdf.global_attributes"] = data.attributes
    if data.numrecs is not None:
        metadata["netcdf.numrecs"] = int(data.numrecs)

    matrices = [variable for variable in variables if variable.values.ndim >= 2]
    if matrices:
        target = max(matrices, key=lambda variable: (variable.values.size, variable.name))
        axis_index = _axis_index(target, data)
        y = _matrix(target.values, axis_index)
        axis_dim = target.dims[axis_index] if target.dims else None
        x = data.dimension_axes.get(axis_dim) if axis_dim is not None else None
        if x is None or x.size != y.shape[0]:
            x = np.arange(y.shape[0], dtype=np.float64)
        series_dim = next(
            (dim for index, dim in enumerate(target.dims) if index != axis_index),
            None,
        )
        x_name = axis_dim
        y_name = target.name
        unit = _unit_from_text(_unit_text(target.attributes))
        if unit is None and axis_dim is not None:
            unit = _unit_from_text(data.dimension_units.get(axis_dim))
    else:
        x_name, y_name, x, y, unit = _select_vectors(variables, data)

    x, y = _increasing(x, y)
    metadata["netcdf.x_variable"] = x_name
    metadata["netcdf.y_variable"] = y_name

    kwargs: dict[str, Any] = {}
    if matrices:
        series_coordinate = data.dimension_axes.get(series_dim) if series_dim is not None else None
        has_coordinate = series_dim is not None and series_dim in data.coordinate_dimensions
        if (
            has_coordinate
            and series_coordinate is not None
            and series_coordinate.size == y.shape[1]
        ):
            kwargs["z"] = Axis(series_coordinate, label=series_dim)

    provenance = Provenance(
        format_name="netcdf",
        producer="NetCDF",
        source_path=source_path,
        spec_revision=data.version,
        notes=(
            "NetCDF classic (stdlib parser)"
            if data.container == "classic"
            else "NetCDF-4 via h5py",
        ),
    )
    return Dataset(
        x=Axis(x, unit=unit, label=x_name),
        y=y,
        metadata=metadata,
        provenance=provenance,
        **kwargs,
    )


def _select_vectors(
    variables: list[VariableData],
    data: NetCDFData,
) -> tuple[str | None, str | None, np.ndarray, np.ndarray, str | None]:
    """Choose an axis vector and stack the remaining one-dimensional variables."""
    vectors = [variable for variable in variables if variable.values.ndim == 1]
    if not vectors:
        raise FormatError("NetCDF file has no numeric variables to read", format_name="netcdf")

    axis = min(
        vectors,
        key=lambda variable: (
            not _is_axis_name(variable.name),
            _unit_from_text(_unit_text(variable.attributes)) is None,
            variable.name,
        ),
    )
    series = [variable for variable in vectors if variable.name != axis.name]
    if not series:
        series = vectors
        axis = None

    length = min([variable.values.size for variable in ([axis] if axis else []) + series])
    x = axis.values[:length] if axis is not None else np.arange(length, dtype=np.float64)
    columns = [variable.values[:length] for variable in series]
    y = columns[0] if len(columns) == 1 else np.column_stack(columns)
    unit = _unit_from_text(_unit_text(axis.attributes)) if axis is not None else None
    name = series[0].name if len(series) == 1 else None
    return (axis.name if axis else None), name, x, y, unit


def _axis_index(variable: VariableData, data: NetCDFData) -> int:
    """The index of the independent-variable dimension."""
    for index, dim in enumerate(variable.dims):
        if _is_axis_name(dim):
            return index
        if _unit_from_text(data.dimension_units.get(dim)) is not None:
            return index
    return 0


def _matrix(values: np.ndarray, axis_index: int) -> np.ndarray:
    """Move the axis dimension first and flatten every other dimension."""
    moved = np.moveaxis(values, axis_index, 0)
    return moved.reshape(moved.shape[0], -1)


def _increasing(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    if x.size > 1 and np.all(np.diff(x) < 0):
        return x[::-1].copy(), y[::-1].copy()
    return x, y


def _is_axis_name(name: str | None) -> bool:
    if not name:
        return False
    return name.strip().lower() in AXIS_NAMES


def _unit_text(attributes: dict[str, Any] | None) -> str | None:
    if not attributes:
        return None
    for name in UNIT_ATTRIBUTES:
        if name in attributes:
            return str(attributes[name])
    return None


def _unit_from_text(text: str | None) -> str | None:
    if text is None:
        return None
    lowered = text.strip().lower()
    for fragment, unit in AXIS_UNIT_HINTS.items():
        if fragment in lowered:
            return unit
    return None
