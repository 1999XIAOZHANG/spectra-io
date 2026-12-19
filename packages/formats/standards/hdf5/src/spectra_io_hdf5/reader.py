"""Read a generic HDF5 file as spectra.

HDF5 is a container, not a vendor layout, so there is no single table to parse.
The reader looks for the largest numeric dataset as the measurement block and
for a one-dimensional dataset of the same length as the independent variable.
Everything else is reported through metadata so a caller can see what was
found.

h5py is an optional dependency: without it the reader raises
:class:`spectra_io.MissingExtraError`, never an ``ImportError``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, MissingExtraError, Provenance

from .constants import (
    AXIS_ATTRIBUTES,
    AXIS_NAMES,
    AXIS_UNIT_HINTS,
    DEPENDENCY_HINT,
    DEPENDENCY_PACKAGE,
    EXTRA,
    MAX_DIMS,
    UNIT_ATTRIBUTES,
)

#: What h5py raises on a damaged container, beyond the open call.
HDF5_ERRORS = (OSError, RuntimeError, ValueError)


def read_hdf5(path: Path | str) -> Dataset:
    """Read a generic HDF5 file into a Dataset."""
    h5py = _import_h5py()
    path = Path(path)
    try:
        handle = h5py.File(path, "r")
    except OSError as exc:
        raise FormatError(f"could not open HDF5 file: {exc}", format_name="hdf5") from exc
    try:
        try:
            return _dataset_from_handle(h5py, handle, source_path=str(path))
        finally:
            handle.close()
    except FormatError:
        raise
    except HDF5_ERRORS as exc:
        raise FormatError(
            f"the HDF5 file is damaged and cannot be traversed: {exc}",
            format_name="hdf5",
        ) from exc


def _import_h5py():
    """Import h5py lazily so the default installation stays numpy-only."""
    try:
        import h5py
    except ImportError as exc:
        raise MissingExtraError(
            f"HDF5 support needs h5py; {DEPENDENCY_HINT}",
            package=DEPENDENCY_PACKAGE,
            extra=EXTRA,
        ) from exc
    return h5py


def _dataset_from_handle(h5py, handle, *, source_path: str) -> Dataset:
    datasets: dict[str, Any] = {}

    def collect(name: str, obj: Any) -> None:
        if isinstance(obj, h5py.Dataset):
            datasets[name] = obj

    handle.visititems(collect)
    if not datasets:
        raise FormatError("HDF5 file contains no datasets", format_name="hdf5")

    arrays: dict[str, np.ndarray] = {}
    attributes: dict[str, dict[str, Any]] = {}
    for name in sorted(datasets):
        dataset = datasets[name]
        values = _numeric_values(dataset)
        if values is None:
            continue
        arrays[name] = values
        attributes[name] = _attributes(dataset.attrs)
    if not arrays:
        raise FormatError("HDF5 file contains no numeric datasets", format_name="hdf5")

    metadata = Metadata()
    metadata["hdf5.root_attributes"] = _attributes(handle.attrs)
    metadata["hdf5.datasets"] = sorted(datasets)
    metadata["hdf5.numeric_datasets"] = sorted(arrays)

    axis_name, x, matrix_name, y = _select(arrays, attributes)
    metadata["hdf5.x_dataset"] = axis_name
    metadata["hdf5.y_dataset"] = matrix_name
    if axis_name is not None:
        metadata["hdf5.x_attributes"] = attributes.get(axis_name, {})
    if matrix_name is not None:
        metadata["hdf5.y_attributes"] = attributes.get(matrix_name, {})

    unit = _unit_from_text(_unit_text(attributes.get(axis_name) if axis_name else None))
    provenance = Provenance(
        format_name="hdf5",
        producer="HDF5 / h5py",
        source_path=source_path,
        spec_revision="HDF5 file format specification",
        notes=("generic HDF5 heuristic selection",),
    )
    return Dataset(
        x=Axis(x, unit=unit, label=_basename(axis_name)),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _numeric_values(dataset: Any) -> np.ndarray | None:
    """Return a numeric dataset as float64, or None when it is not usable."""
    if dataset.dtype.kind not in "fiu":
        return None
    if dataset.size == 0:
        return None
    if dataset.ndim > MAX_DIMS:
        return None
    values = np.asarray(dataset[()], dtype=np.float64)
    return values if values.size else None


def _select(
    arrays: dict[str, np.ndarray],
    attributes: dict[str, dict[str, Any]],
) -> tuple[str | None, np.ndarray, str | None, np.ndarray]:
    """Pick (axis name, axis, block name, block) from the numeric datasets."""
    matrices = [(name, values) for name, values in arrays.items() if values.ndim >= 2]
    if matrices:
        matrix_name, matrix = max(matrices, key=lambda item: (item[1].size, item[0]))
        axis_name, x = _axis_for(arrays, attributes, matrix)
        if x is None:
            x = np.arange(matrix.shape[0], dtype=np.float64)
        y = _orient(matrix, x.size)
        if y.shape[0] != x.size:
            x = np.arange(y.shape[0], dtype=np.float64)
        x, y = _increasing(x, y)
        return axis_name, x, matrix_name, y

    vectors = sorted(arrays.items())
    axis_name, x = _axis_for(arrays, attributes, None)
    if x is None:
        axis_name = None
        x = np.arange(vectors[0][1].size, dtype=np.float64)

    series = [(name, values) for name, values in vectors if name != axis_name]
    if not series:
        series = vectors
        x = np.arange(series[0][1].size, dtype=np.float64)
    length = min([x.size] + [values.size for _, values in series])
    columns = [values[:length] for _, values in series]
    y = columns[0] if len(columns) == 1 else np.column_stack(columns)
    name = series[0][0] if len(series) == 1 else None
    x, y = _increasing(x[:length], y)
    return axis_name, x, name, y


def _axis_for(
    arrays: dict[str, np.ndarray],
    attributes: dict[str, dict[str, Any]],
    matrix: np.ndarray | None,
) -> tuple[str | None, np.ndarray | None]:
    """Find the independent-variable dataset."""
    lengths = set(matrix.shape) if matrix is not None else set()
    candidates = [
        (name, values)
        for name, values in arrays.items()
        if values.ndim == 1 and (not lengths or values.size in lengths)
    ]
    if not candidates:
        return None, None

    def rank(item: tuple[str, np.ndarray]) -> tuple:
        name, values = item
        basename = _basename(name)
        lowered = basename.strip().lower()
        attrs = attributes.get(name, {})
        named = lowered in AXIS_NAMES
        unit_hit = _unit_from_text(_unit_text(attrs)) is not None
        axis_flag = any(
            str(attrs[key]).strip().lower() in {"x", "wavelength", "wavenumber", "axis"}
            for key in AXIS_ATTRIBUTES
            if key in attrs
        )
        first_dim = matrix is not None and values.size == matrix.shape[0]
        return (
            not (named or unit_hit or axis_flag),
            not named,
            not first_dim,
            basename,
        )

    name, values = min(candidates, key=rank)
    return name, values


def _orient(matrix: np.ndarray, axis_size: int) -> np.ndarray:
    """Move the independent-variable axis first and flatten extra dimensions."""
    if matrix.ndim == 1:
        return matrix
    if matrix.ndim == 2:
        if matrix.shape[0] == axis_size:
            return matrix
        if matrix.shape[1] == axis_size:
            return matrix.T
        return matrix
    if matrix.shape[0] == axis_size:
        return matrix.reshape(axis_size, -1)
    if matrix.shape[-1] == axis_size:
        return np.moveaxis(matrix, -1, 0).reshape(axis_size, -1)
    return matrix.reshape(matrix.shape[0], -1)


def _increasing(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Flip a descending axis so the data model always sees an ascending one."""
    if x.size > 1 and np.all(np.diff(x) < 0):
        return x[::-1].copy(), y[::-1].copy()
    return x, y


def _attributes(attrs: Any) -> dict[str, Any]:
    """Convert h5py attributes into plain Python values."""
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


def _unit_text(attributes: dict[str, Any] | None) -> str | None:
    if not attributes:
        return None
    for key in UNIT_ATTRIBUTES:
        if key in attributes:
            return str(attributes[key])
    return None


def _unit_from_text(text: str | None) -> str | None:
    if text is None:
        return None
    lowered = text.strip().lower()
    for fragment, unit in AXIS_UNIT_HINTS.items():
        if fragment in lowered:
            return unit
    return None


def _basename(name: str | None) -> str | None:
    if name is None:
        return None
    return name.rsplit("/", 1)[-1]
