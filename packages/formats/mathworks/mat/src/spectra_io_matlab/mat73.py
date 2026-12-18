"""Read MATLAB MAT v7.3 files, which are HDF5 documents.

MAT v7.3 keeps MATLAB arrays in HDF5 with two conventions that matter:

- the dimension order is reversed, because MATLAB is column-major while HDF5
  stores row-major;
- the MATLAB type is recorded in the ``MATLAB_class`` attribute.

h5py is an optional dependency; without it the reader raises
:class:`spectra_io.MissingExtraError`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, MissingExtraError, Provenance

from .constants import (
    HDF5_DEPENDENCY_HINT,
    HDF5_DEPENDENCY_PACKAGE,
    HDF5_EXTRA,
    MAT73_NUMERIC_CLASSES,
    MAT73_VERSION,
)


def read_mat_v73(path: Path | str) -> Dataset:
    """Read a MAT v7.3 (HDF5) file into a Dataset."""
    h5py = import_h5py()
    path = Path(path)
    try:
        handle = h5py.File(path, "r")
    except OSError as exc:
        raise FormatError(f"could not open MAT v7.3 file: {exc}", format_name="matlab") from exc

    arrays: dict[str, np.ndarray] = {}
    classes: dict[str, str] = {}
    skipped: list[str] = []
    with handle:
        for name in handle.keys():
            node = handle[name]
            if not isinstance(node, h5py.Dataset):
                skipped.append(name)
                continue
            label = _matlab_class(node)
            classes[name] = label or ""
            values = _numeric_array(node, label)
            if values is None:
                skipped.append(name)
                continue
            arrays[name] = values
        root_attributes = _attributes(handle.attrs)

    if not arrays:
        raise FormatError("MAT v7.3 file contains no numeric variables", format_name="matlab")

    # Imported late to keep the module free of a circular import.
    from .reader import _select_arrays

    metadata = Metadata()
    metadata["mat.container"] = "hdf5"
    metadata["mat.version"] = MAT73_VERSION
    metadata["mat.variables"] = sorted(classes)
    metadata["mat.classes"] = classes
    metadata["mat.skipped_variables"] = sorted(skipped)
    metadata["mat.root_attributes"] = root_attributes
    x, y, x_name, y_name, unit = _select_arrays(arrays, metadata)
    metadata["mat.x_variable"] = x_name
    metadata["mat.y_variable"] = y_name

    provenance = Provenance(
        format_name="matlab",
        producer="MATLAB",
        source_path=str(path),
        spec_revision="MAT v7.3 (HDF5)",
        notes=("MAT v7.3 HDF5 container",),
    )
    return Dataset(
        x=Axis(x, unit=unit, label=x_name),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def import_h5py():
    """Import h5py lazily so the default installation stays numpy-only."""
    try:
        import h5py
    except ImportError as exc:
        raise MissingExtraError(
            f"MAT v7.3 support needs h5py; {HDF5_DEPENDENCY_HINT}",
            package=HDF5_DEPENDENCY_PACKAGE,
            extra=HDF5_EXTRA,
        ) from exc
    return h5py


def _matlab_class(node: Any) -> str | None:
    value = node.attrs.get("MATLAB_class")
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, str):
        return value
    return None


def _numeric_array(node: Any, label: str | None) -> np.ndarray | None:
    """Return a MATLAB numeric array in MATLAB dimension order."""
    if label is not None and label not in MAT73_NUMERIC_CLASSES:
        return None
    if node.dtype.kind not in "fiu" or node.size == 0:
        return None
    values = np.asarray(node[()], dtype=np.float64)
    if values.ndim == 0:
        return None
    # HDF5 stores the reversed MATLAB shape, so transposing restores it.
    return values.T if values.ndim >= 2 else values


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
