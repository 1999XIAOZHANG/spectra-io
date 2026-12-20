"""Read a generic HDF5 file as spectra.

HDF5 is a container, not a vendor layout, so there is no single table to parse.
The reader looks for the largest numeric dataset as the measurement block and
for a one-dimensional dataset of the same length as the independent variable.
Everything else is reported through metadata so a caller can see what was
found.

``lazy=True`` maps a contiguous, uncompressed, native float64 block with
:class:`~spectra_io.MemmapSpec` instead of loading it. A chunked, compressed,
non-float64 or non-contiguous block is read normally and the reason is written
to ``metadata["lazy.reason"]``; laziness is never claimed falsely.

h5py is an optional dependency: without it the reader raises
:class:`spectra_io.MissingExtraError`, never an ``ImportError``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from spectra_io import (
    LAZY_ACTIVE,
    LAZY_REASON,
    LAZY_REQUESTED,
    Axis,
    Dataset,
    FormatError,
    MemmapSpec,
    Metadata,
    MissingExtraError,
    Provenance,
    Signal,
)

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


@dataclass(frozen=True)
class _Node:
    """A numeric HDF5 dataset described without reading its payload."""

    name: str
    dataset: Any
    shape: tuple[int, ...]
    dtype: np.dtype

    @property
    def ndim(self) -> int:
        return len(self.shape)

    @property
    def size(self) -> int:
        return int(math.prod(self.shape))


def read_hdf5(path: Path | str, *, lazy: bool = False) -> Dataset:
    """Read a generic HDF5 file into a Dataset.

    ``lazy=True`` keeps a mappable measurement block as a read-only memmap and
    reports why it could not when it has to fall back to loading.
    """
    h5py = _import_h5py()
    path = Path(path)
    try:
        handle = h5py.File(path, "r")
    except OSError as exc:
        raise FormatError(f"could not open HDF5 file: {exc}", format_name="hdf5") from exc
    try:
        try:
            return _dataset_from_handle(h5py, handle, source_path=str(path), lazy=lazy)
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


def _dataset_from_handle(h5py, handle, *, source_path: str, lazy: bool = False) -> Dataset:
    datasets: dict[str, Any] = {}

    def collect(name: str, obj: Any) -> None:
        if isinstance(obj, h5py.Dataset):
            datasets[name] = obj

    handle.visititems(collect)
    if not datasets:
        raise FormatError("HDF5 file contains no datasets", format_name="hdf5")

    nodes: dict[str, _Node] = {}
    for name in sorted(datasets):
        node = _node(name, datasets[name])
        if node is not None:
            nodes[name] = node
    if not nodes:
        raise FormatError("HDF5 file contains no numeric datasets", format_name="hdf5")

    attributes = {name: _attributes(datasets[name].attrs) for name in nodes}

    metadata = Metadata()
    metadata["hdf5.root_attributes"] = _attributes(handle.attrs)
    metadata["hdf5.datasets"] = sorted(datasets)
    metadata["hdf5.numeric_datasets"] = sorted(nodes)

    reason: str | None = None
    matrix, axis_name = _choose_matrix(nodes, attributes)
    if matrix is not None:
        x = _read_axis(nodes, axis_name)
        if x is None:
            x = np.arange(matrix.shape[0], dtype=np.float64)
        operation = _orientation(matrix.shape, x.size)
        y: np.ndarray | None = None
        if lazy:
            y, reason = _lazy_block(source_path, h5py, matrix, operation)
        if y is None:
            y = _apply_orientation(_read_values(matrix.dataset), operation)
        if y.shape[0] != x.size:
            x = np.arange(y.shape[0], dtype=np.float64)
        x, y = _increasing(x, y, copy=not isinstance(y, np.memmap))
        matrix_name = matrix.name
    else:
        axis_name, x, matrix_name, y, reason = _select_vectors(
            source_path, h5py, nodes, attributes, lazy, reason
        )

    metadata["hdf5.x_dataset"] = axis_name
    metadata["hdf5.y_dataset"] = matrix_name
    if axis_name is not None:
        metadata["hdf5.x_attributes"] = attributes.get(axis_name, {})
    if matrix_name is not None:
        metadata["hdf5.y_attributes"] = attributes.get(matrix_name, {})

    if lazy and reason is not None:
        metadata[LAZY_REQUESTED] = True
        metadata[LAZY_ACTIVE] = False
        metadata[LAZY_REASON] = reason

    unit = _unit_from_text(_unit_text(attributes.get(axis_name) if axis_name else None))
    provenance = Provenance(
        format_name="hdf5",
        producer="HDF5 / h5py",
        source_path=source_path,
        spec_revision="HDF5 file format specification",
        notes=("generic HDF5 heuristic selection",),
    )
    return _build_dataset(
        x,
        y,
        unit=unit,
        axis_name=axis_name,
        metadata=metadata,
        provenance=provenance,
    )


def _build_dataset(
    x: np.ndarray,
    y: np.ndarray,
    *,
    unit: str | None,
    axis_name: str | None,
    metadata: Metadata,
    provenance: Provenance,
) -> Dataset:
    """Build the legacy x/y dataset, keeping a memory-mapped block mapped.

    ``np.asarray`` on a ``np.memmap`` returns a plain ndarray, so the legacy
    ``Dataset(x=..., y=...)`` constructor would drop the view. A mapped block is
    therefore handed to a Signal directly, with the same dims and coordinates
    the legacy constructor would produce.
    """
    axis = Axis(x, unit=unit, label=_basename(axis_name))
    if not isinstance(y, np.memmap):
        return Dataset(x=axis, y=y, metadata=metadata, provenance=provenance)

    dims = ("x",)
    coords: dict[str, Axis] = {"x": axis}
    if y.ndim == 2:
        dims = ("x", "series")
        coords["series"] = Axis(np.arange(y.shape[1], dtype=np.float64), label="series")
    signal = Signal(values=y, dims=dims, coords=coords, role="sample", axis_dim="x")
    return Dataset(
        signals=(signal,),
        metadata=metadata,
        provenance=provenance,
        _z_explicit=False,
    )


def _node(name: str, dataset: Any) -> _Node | None:
    """Describe one numeric dataset, or None when the reader would skip it."""
    if dataset.dtype.kind not in "fiu":
        return None
    if dataset.size == 0:
        return None
    if dataset.ndim > MAX_DIMS:
        return None
    return _Node(
        name=name,
        dataset=dataset,
        shape=tuple(int(size) for size in dataset.shape),
        dtype=np.dtype(dataset.dtype),
    )


def _read_axis(nodes: dict[str, _Node], axis_name: str | None) -> np.ndarray | None:
    if axis_name is None:
        return None
    return _read_values(nodes[axis_name].dataset)


def _read_values(dataset: Any) -> np.ndarray:
    """Read one numeric dataset into memory as float64."""
    return np.asarray(dataset[()], dtype=np.float64)


def _choose_matrix(
    nodes: dict[str, _Node],
    attributes: dict[str, dict[str, Any]],
) -> tuple[_Node | None, str | None]:
    """Pick the largest block (>= 2-D) and its independent-variable dataset."""
    matrices = [node for node in nodes.values() if node.ndim >= 2]
    if not matrices:
        return None, None
    matrix = max(matrices, key=lambda node: (node.size, node.name))
    return matrix, _axis_for(nodes, attributes, matrix)


def _select_vectors(
    source_path: str,
    h5py,
    nodes: dict[str, _Node],
    attributes: dict[str, dict[str, Any]],
    lazy: bool,
    reason: str | None,
) -> tuple[str | None, np.ndarray, str | None, np.ndarray, str | None]:
    """The no-matrix branch: one axis plus one or more one-dimensional series."""
    vectors = [nodes[name] for name in sorted(nodes)]
    axis_name = _axis_for(nodes, attributes, None)
    x = _read_axis(nodes, axis_name)
    if x is None:
        axis_name = None
        x = np.arange(vectors[0].size, dtype=np.float64)

    series = [node for node in vectors if node.name != axis_name]
    if not series:
        series = vectors
        x = np.arange(series[0].size, dtype=np.float64)
    length = min([x.size] + [node.size for node in series])
    columns: list[np.ndarray] = []
    for node in series:
        column = None
        if lazy and len(series) == 1:
            column, reason = _lazy_block(source_path, h5py, node, "identity")
        if column is None:
            column = _read_values(node.dataset)
        columns.append(column[:length])
    if len(columns) == 1:
        y = columns[0]
        matrix_name = series[0].name
    else:
        if lazy and reason is None:
            reason = "several 1-D datasets are stacked into columns with np.column_stack"
        y = np.column_stack(columns)
        matrix_name = None
    x, y = _increasing(x[:length], y, copy=not isinstance(y, np.memmap))
    return axis_name, x, matrix_name, y, reason


def _axis_for(
    nodes: dict[str, _Node],
    attributes: dict[str, dict[str, Any]],
    matrix: _Node | None,
) -> str | None:
    """Find the independent-variable dataset."""
    lengths = set(matrix.shape) if matrix is not None else set()
    candidates = [
        node
        for node in nodes.values()
        if node.ndim == 1 and (not lengths or node.size in lengths)
    ]
    if not candidates:
        return None

    def rank(node: _Node) -> tuple:
        basename = _basename(node.name)
        lowered = basename.strip().lower()
        attrs = attributes.get(node.name, {})
        named = lowered in AXIS_NAMES
        unit_hit = _unit_from_text(_unit_text(attrs)) is not None
        axis_flag = any(
            str(attrs[key]).strip().lower() in {"x", "wavelength", "wavenumber", "axis"}
            for key in AXIS_ATTRIBUTES
            if key in attrs
        )
        first_dim = matrix is not None and node.size == matrix.shape[0]
        return (
            not (named or unit_hit or axis_flag),
            not named,
            not first_dim,
            basename,
        )

    return min(candidates, key=rank).name


def _orientation(shape: tuple[int, ...], axis_size: int) -> str:
    """How the measurement block must be reoriented into (points, series)."""
    if len(shape) == 1:
        return "identity"
    if len(shape) == 2:
        if shape[0] == axis_size:
            return "identity"
        if shape[1] == axis_size:
            return "transpose"
        return "identity"
    if shape[0] == axis_size:
        return "reshape"
    if shape[-1] == axis_size:
        return "moveaxis"
    return "reshape_first"


def _apply_orientation(values: np.ndarray, operation: str) -> np.ndarray:
    """Apply :func:`_orientation` to the actual block."""
    if operation == "transpose":
        return values.T
    if operation in ("reshape", "reshape_first"):
        return values.reshape(values.shape[0], -1)
    if operation == "moveaxis":
        return np.moveaxis(values, -1, 0).reshape(values.shape[0], -1)
    return values


def _lazy_block(
    source_path: str | None,
    h5py,
    node: _Node,
    operation: str,
) -> tuple[np.memmap | None, str | None]:
    """Map one contiguous float64 block, or explain why it cannot be mapped."""
    if node.dtype != np.dtype(np.float64):
        return None, (
            f"dataset {node.name!r} is {node.dtype}; memmap needs native float64"
        )
    if node.ndim == 1 and operation != "identity":
        return None, f"dataset {node.name!r} needs a reshape before it can be mapped"
    if operation == "moveaxis":
        return None, (
            f"dataset {node.name!r} puts the axis last above 2-D; "
            "orienting it would copy the whole block"
        )
    offset = _contiguous_offset(h5py, node.dataset)
    if offset is None:
        return None, (
            f"dataset {node.name!r} is chunked, compressed or not stored contiguously; "
            "memmap needs a contiguous, uncompressed block"
        )
    if source_path is None:
        return None, f"dataset {node.name!r} has no source path to map"
    try:
        spec = MemmapSpec(path=source_path, dtype="f8", shape=node.shape, offset=offset)
        view = spec.open()
    except FormatError as exc:
        # A truncated dataset is a malformed file: fail now, not on access.
        raise FormatError(
            f"the HDF5 dataset {node.name!r} does not fit the file: {exc}",
            format_name="hdf5",
        ) from exc
    oriented = _apply_orientation(view, operation)
    if not isinstance(oriented, np.memmap):
        return None, f"orienting dataset {node.name!r} would copy the whole block"
    return oriented, None


def _contiguous_offset(h5py, dataset: Any) -> int | None:
    """The byte offset of a contiguous, uncompressed, in-file dataset."""
    try:
        if dataset.chunks is not None or dataset.compression is not None:
            return None
        if bool(getattr(dataset, "is_virtual", False)):
            return None
        if getattr(dataset, "external", None):
            return None
        if dataset.id.get_create_plist().get_layout() != h5py.h5d.CONTIGUOUS:
            return None
        offset = dataset.id.get_offset()
    except (AttributeError, OSError, RuntimeError, ValueError):
        return None
    if offset is None or int(offset) < 0:
        return None
    return int(offset)


def _increasing(x: np.ndarray, y: np.ndarray, *, copy: bool) -> tuple[np.ndarray, np.ndarray]:
    """Flip a descending axis so the data model always sees an ascending one."""
    if x.size > 1 and np.all(np.diff(x) < 0):
        if copy:
            return x[::-1].copy(), y[::-1].copy()
        return x[::-1], y[::-1]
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
