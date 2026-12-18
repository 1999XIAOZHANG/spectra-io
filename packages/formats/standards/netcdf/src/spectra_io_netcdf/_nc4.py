"""Read NetCDF-4 files, which are HDF5 documents, through h5py.

NetCDF-4 keeps the classic model on top of HDF5:

- every dimension is a dataset carrying ``CLASS="DIMENSION_SCALE"``;
- every variable is a dataset whose dimensions are attached to those scales;
- attributes are the HDF5 attributes of the dataset, and global attributes are
  the attributes of the root group.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from spectra_io import FormatError, MissingExtraError

from ._model import NetCDFData, VariableData
from .constants import (
    DEPENDENCY_HINT,
    DEPENDENCY_PACKAGE,
    EXTRA,
    FILL_ATTRIBUTES,
    NC4_DIMENSION_CLASS,
    UNIT_ATTRIBUTES,
)


def import_h5py():
    """Import h5py lazily so the default installation stays numpy-only."""
    try:
        import h5py
    except ImportError as exc:
        raise MissingExtraError(
            f"NetCDF-4 support needs h5py; {DEPENDENCY_HINT}",
            package=DEPENDENCY_PACKAGE,
            extra=EXTRA,
        ) from exc
    return h5py


def read_nc4(path: Path | str) -> NetCDFData:
    """Read a NetCDF-4 file into the container-neutral structure."""
    h5py = import_h5py()
    path = Path(path)
    try:
        handle = h5py.File(path, "r")
    except OSError as exc:
        raise FormatError(f"could not open NetCDF-4 file: {exc}", format_name="netcdf") from exc

    scales: dict[str, tuple[np.ndarray, dict[str, Any]]] = {}
    variables: list[VariableData] = []

    def visit(name: str, obj: Any) -> None:
        if not isinstance(obj, h5py.Dataset):
            return
        values = _numeric_values(obj)
        if values is None:
            return
        attributes = _attributes(obj.attrs)
        if _is_dimension_scale(obj):
            scales[_basename(name)] = (values, attributes)
            return
        fill = _fill_value(attributes)
        if fill is not None and values.dtype.kind == "f":
            values = np.where(values == fill, np.nan, values)
        variables.append(
            VariableData(
                name=name,
                values=values,
                dims=_dimension_names(obj),
                attributes=attributes,
            )
        )

    with handle:
        handle.visititems(visit)
        global_attributes = _attributes(handle.attrs)

    if not variables:
        raise FormatError("NetCDF-4 file contains no numeric variables", format_name="netcdf")

    dimension_axes = {name: values for name, (values, _attrs) in scales.items()}
    dimension_units = {
        name: _unit_text(attributes) for name, (_values, attributes) in scales.items()
    }
    return NetCDFData(
        container="netcdf4",
        version="NetCDF-4 (HDF5)",
        variables=tuple(variables),
        dimension_axes=dimension_axes,
        dimension_units=dimension_units,
        attributes=global_attributes,
        coordinate_dimensions=frozenset(dimension_axes),
    )


def _numeric_values(dataset: Any) -> np.ndarray | None:
    if dataset.dtype.kind not in "fiu":
        return None
    if dataset.size == 0:
        return None
    values = np.asarray(dataset[()], dtype=np.float64)
    return values if values.size else None


def _is_dimension_scale(dataset: Any) -> bool:
    marker = dataset.attrs.get("CLASS")
    if isinstance(marker, bytes):
        return marker == NC4_DIMENSION_CLASS
    if isinstance(marker, str):
        return marker.encode("utf-8") == NC4_DIMENSION_CLASS
    return False


def _dimension_names(dataset: Any) -> tuple[str, ...]:
    names = []
    for index in range(dataset.ndim):
        try:
            scale = dataset.dims[index][0]
        except (IndexError, KeyError, RuntimeError):
            scale = None
        if scale is None:
            names.append(f"dim{index}")
        else:
            names.append(_basename(scale.name))
    return tuple(names)


def _attributes(attrs: Any) -> dict[str, Any]:
    return {str(key): _plain(attrs[key]) for key in attrs}


def _plain(value: Any) -> Any:
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, np.ndarray):
        if value.ndim == 0:
            return _plain(value.item())
        return [_plain(item) for item in value.tolist()]
    if isinstance(value, np.generic):
        return _plain(value.item())
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value


def _fill_value(attributes: dict[str, Any]) -> float | None:
    for name in FILL_ATTRIBUTES:
        if name in attributes:
            values = np.asarray(attributes[name], dtype=np.float64).ravel()
            if values.size:
                return float(values[0])
    return None


def _unit_text(attributes: dict[str, Any]) -> str | None:
    for name in UNIT_ATTRIBUTES:
        if name in attributes:
            return str(attributes[name])
    return None


def _basename(name: str) -> str:
    return name.rsplit("/", 1)[-1]
