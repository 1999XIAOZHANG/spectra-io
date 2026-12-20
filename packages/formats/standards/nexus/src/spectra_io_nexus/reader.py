"""Read a NeXus file through the generic ``NXdata`` contract.

NeXus is an HDF5 application standard. Instead of one reader per application
definition (``NXxas``, ``NXmpes``, ``NXxps``, ...), this module reads the one
stable layout every definition shares:

* a root ``NXentry`` group;
* one or more ``NXdata`` groups inside it;
* ``@signal`` naming the measured dataset, ``@axes`` naming one axis per
  dimension and ``@units`` carrying the units.

``entry/definition`` is copied into metadata and never used to choose a code
path, so an unknown application definition still reads as long as its NXdata
group is well formed.

h5py is an optional dependency: without it the reader raises
:class:`spectra_io.MissingExtraError`, never an ``ImportError``.
"""

from __future__ import annotations

import posixpath
from pathlib import Path
from typing import Any

import numpy as np
from spectra_io import (
    LAZY_ACTIVE,
    LAZY_REASON,
    LAZY_REQUESTED,
    ROLE_SAMPLE,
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
    AXES_ATTRIBUTE,
    AXIS_DIM,
    DEFINITION_DATASET,
    DEPENDENCY_PACKAGE,
    EXTRA,
    INDEX_AXIS,
    INDEX_LABEL,
    INSTRUMENT_GROUP,
    MAX_DATASET_BYTES,
    META,
    MONOCHROMATOR_GROUP,
    NAME_DATASET,
    NX_CLASS,
    NX_DATA,
    NX_ENTRY,
    SERIES_DIM,
    SERIES_LABEL,
    SIGNAL_ATTRIBUTE,
    SIGNAL_FLAG_VALUES,
    SOURCE_GROUP,
    TYPE_DATASET,
    UNITS_ATTRIBUTE,
)

#: What h5py raises on a damaged container, beyond the open call.
HDF5_ERRORS = (OSError, RuntimeError, ValueError)


def read_nexus(path: Path | str, *, lazy: bool = False) -> Dataset:
    """Read a NeXus file into a Dataset with one signal per NXdata group.

    ``lazy=True`` maps a contiguous, uncompressed, native float64 signal block.
    A block that cannot be mapped is read normally and the reason is written to
    ``metadata["lazy.reason"]``; laziness is never claimed falsely.
    """
    h5py = _import_h5py()
    path = Path(path)
    try:
        handle = h5py.File(path, "r")
    except OSError as exc:
        raise FormatError(f"could not open NeXus file: {exc}", format_name="nexus") from exc
    try:
        try:
            return _dataset_from_handle(h5py, handle, source_path=str(path), lazy=lazy)
        finally:
            handle.close()
    except FormatError:
        raise
    except HDF5_ERRORS as exc:
        raise FormatError(
            f"the NeXus file is damaged and cannot be traversed: {exc}",
            format_name="nexus",
        ) from exc


def _import_h5py():
    """Import h5py lazily so the default installation stays numpy-only."""
    try:
        import h5py
    except ImportError as exc:
        raise MissingExtraError(
            "NeXus requires spectra-io-nexus[hdf5] (h5py>=3.8)",
            package=DEPENDENCY_PACKAGE,
            extra=EXTRA,
        ) from exc
    return h5py


def _dataset_from_handle(h5py, handle, *, source_path: str, lazy: bool = False) -> Dataset:
    entries = _entry_groups(h5py, handle)
    if not entries:
        raise FormatError(
            "not a NeXus file: no root group has NX_class='NXentry'",
            format_name="nexus",
        )

    signals: list[Signal] = []
    records: list[dict[str, Any]] = []
    entry_metadata: dict[str, dict[str, Any]] = {}
    lazy_reasons: list[str] = []

    for entry_name, entry in entries:
        definition = _definition(h5py, entry)
        entry_metadata[entry_name] = {
            "definition": definition,
            **_entry_info(h5py, entry),
        }
        for data_name, data_group in _nxdata_groups(h5py, entry):
            signal, record = _signal_from_nxdata(
                h5py,
                entry_name=entry_name,
                definition=definition,
                data_name=data_name,
                data_group=data_group,
                lazy=lazy,
            )
            if "lazy_reason" in record:
                lazy_reasons.append(str(record.pop("lazy_reason")))
            signals.append(signal)
            records.append(record)

    if not signals:
        raise FormatError("NeXus file has no NXdata", format_name="nexus")

    primary = records[0]
    primary_entry = primary["entry"]
    primary_info = entry_metadata.get(primary_entry, {})

    metadata = Metadata()
    metadata["vendor"] = {
        "format": "NeXus",
        "definition": primary_info.get("definition"),
        "entry": primary_entry,
        "instrument": primary_info.get("instrument"),
        "source": primary_info.get("source"),
        "monochromator": primary_info.get("monochromator", {}),
    }
    metadata[META + "entries"] = [name for name, _entry in entries]
    metadata[META + "entry_metadata"] = entry_metadata
    metadata[META + "signals"] = records
    metadata[META + "definition"] = primary["definition"]
    metadata[META + "entry"] = primary_entry
    metadata[META + "signal_dataset"] = primary["signal_dataset"]
    metadata[META + "signal_units"] = primary["signal_units"]
    metadata[META + "axes"] = primary["axes"]
    metadata[META + "axis_units"] = primary["axis_units"]
    metadata[META + "axis_units_missing"] = primary["axis_units_missing"]
    metadata[META + "axes_missing"] = primary["axes_missing"]
    metadata[META + "axis_reversed"] = primary["axis_reversed"]
    if lazy and lazy_reasons:
        metadata[LAZY_REQUESTED] = True
        metadata[LAZY_ACTIVE] = False
        metadata[LAZY_REASON] = "; ".join(lazy_reasons)

    provenance = Provenance(
        format_name="nexus",
        producer="NeXus / h5py",
        source_path=source_path,
        spec_revision="NeXus NXDL (NXentry, NXdata)",
        notes=("generic NXdata read; entry/definition is metadata only",),
    )
    return Dataset(signals=signals, primary=0, metadata=metadata, provenance=provenance)


def _entry_groups(h5py, handle) -> list[tuple[str, Any]]:
    """Root groups whose NX_class is NXentry, in file order."""
    groups: list[tuple[str, Any]] = []
    for name, obj in handle.items():
        if isinstance(obj, h5py.Group) and _nx_class(obj) == NX_ENTRY:
            groups.append((name, obj))
    return groups


def _nxdata_groups(h5py, entry) -> list[tuple[str, Any]]:
    """Direct NXdata children of one NXentry, in file order."""
    groups: list[tuple[str, Any]] = []
    for name, obj in entry.items():
        if isinstance(obj, h5py.Group) and _nx_class(obj) == NX_DATA:
            groups.append((name, obj))
    return groups


def _signal_from_nxdata(
    h5py,
    *,
    entry_name: str,
    definition: str | None,
    data_name: str,
    data_group,
    lazy: bool = False,
) -> tuple[Signal, dict[str, Any]]:
    signal_dataset = _select_signal(h5py, data_group)
    values, lazy_reason = _signal_values(signal_dataset, lazy=lazy)
    if values.ndim == 0:
        raise FormatError(
            f"NXdata {data_group.name!r} has a scalar signal dataset",
            format_name="nexus",
        )

    axis_names = _text_list(data_group.attrs.get(AXES_ATTRIBUTE))
    axes = [
        _axis_for_dimension(
            h5py,
            data_group,
            name=axis_names[index] if index < len(axis_names) else INDEX_AXIS,
            size=values.shape[index],
            index=index,
        )
        for index in range(values.ndim)
    ]

    x_axis = Axis(axes[0]["values"], unit=axes[0]["unit"], label=axes[0]["label"])
    reversed_axis = _is_descending(x_axis.values)
    if reversed_axis:
        x_axis = Axis(
            np.asarray(x_axis.values[::-1], dtype=np.float64),
            unit=x_axis.unit,
            label=x_axis.label,
        )

    if values.ndim == 1:
        if reversed_axis:
            values = _reverse(values)
        dims = (AXIS_DIM,)
        coords = {AXIS_DIM: x_axis}
    else:
        flat = values.reshape(values.shape[0], -1)
        if reversed_axis:
            flat = _reverse(flat)
        if values.ndim == 2 and axes[1]["dataset"] is not None:
            series_axis = Axis(
                axes[1]["values"],
                unit=axes[1]["unit"],
                label=axes[1]["label"],
            )
        else:
            series_axis = Axis(
                np.arange(flat.shape[1], dtype=np.float64),
                label=SERIES_LABEL,
            )
        dims = (AXIS_DIM, SERIES_DIM)
        coords = {AXIS_DIM: x_axis, SERIES_DIM: series_axis}
        values = flat

    name = data_group.name.rsplit("/", 1)[-1] or data_name
    signal = Signal(
        values=values,
        dims=dims,
        coords=coords,
        role=ROLE_SAMPLE,
        name=name,
        axis_dim=AXIS_DIM,
    )
    record = {
        "entry": entry_name,
        "definition": definition,
        "nxdata": data_group.name,
        "name": name,
        "signal_dataset": signal_dataset.name,
        "signal_units": _text_attr(signal_dataset, UNITS_ATTRIBUTE),
        "axes": [axis["name"] for axis in axes],
        "axis_datasets": [axis["dataset"] for axis in axes],
        "axis_units": [axis["unit"] for axis in axes],
        "axis_units_missing": [axis["name"] for axis in axes if axis["unit"] is None],
        "axes_missing": not axis_names,
        "axis_reversed": reversed_axis,
        "source_shape": [int(size) for size in signal_dataset.shape],
        "shape": [int(size) for size in values.shape],
    }
    if lazy_reason is not None:
        record["lazy_reason"] = lazy_reason
    return signal, record


def _reverse(values: np.ndarray) -> np.ndarray:
    """Reverse the axis dimension, keeping a memory map mapped."""
    if isinstance(values, np.memmap):
        return values[::-1]
    return values[::-1].copy()


def _signal_values(
    dataset: Any,
    *,
    lazy: bool,
) -> tuple[np.ndarray, str | None]:
    """Return the signal block, mapped when possible, plus a fallback reason."""
    if lazy:
        mapped, reason = _lazy_block(dataset)
        if mapped is not None:
            return mapped, None
        return _numeric_array(dataset, role="signal"), reason
    return _numeric_array(dataset, role="signal"), None


def _lazy_block(dataset: Any) -> tuple[np.memmap | None, str | None]:
    """Map a contiguous, uncompressed, native float64 signal dataset."""
    dtype = np.dtype(dataset.dtype)
    if dtype != np.dtype(np.float64):
        return None, f"signal dataset {dataset.name!r} is {dtype}; memmap needs native float64"
    if dataset.ndim not in (1, 2):
        return None, (
            f"signal dataset {dataset.name!r} is {dataset.ndim}-D; "
            "only 1-D and 2-D blocks are mapped"
        )
    offset = _contiguous_offset(dataset)
    if offset is None:
        return None, (
            f"signal dataset {dataset.name!r} is chunked, compressed or not stored "
            "contiguously; memmap needs a contiguous, uncompressed block"
        )
    filename = dataset.file.filename
    if isinstance(filename, bytes):
        filename = filename.decode("utf-8", errors="replace")
    try:
        spec = MemmapSpec(
            path=filename,
            dtype="f8",
            shape=tuple(int(size) for size in dataset.shape),
            offset=offset,
        )
        return spec.open(), None
    except FormatError as exc:
        # A truncated dataset is a malformed file: fail now, not on access.
        raise FormatError(
            f"the NeXus signal dataset {dataset.name!r} does not fit the file: {exc}",
            format_name="nexus",
        ) from exc


def _contiguous_offset(dataset: Any) -> int | None:
    """The byte offset of a contiguous, uncompressed, in-file dataset."""
    try:
        import h5py
    except ImportError:  # pragma: no cover - the caller already imported it
        return None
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


def _select_signal(h5py, data_group):
    """Resolve ``@signal``, then the old per-dataset flag, then a sole dataset."""
    name = _text_attr(data_group, SIGNAL_ATTRIBUTE)
    if name:
        obj = _resolve(data_group, name)
        if not isinstance(obj, h5py.Dataset):
            raise FormatError(
                f"NXdata {data_group.name!r} @signal {name!r} does not name a dataset",
                format_name="nexus",
            )
        return obj

    flagged = [
        child
        for child in data_group.values()
        if isinstance(child, h5py.Dataset) and _is_signal_flag(child)
    ]
    if len(flagged) == 1:
        return flagged[0]

    numeric = [
        child
        for child in data_group.values()
        if isinstance(child, h5py.Dataset) and child.size and child.dtype.kind in "fiu"
    ]
    if len(numeric) == 1:
        return numeric[0]

    raise FormatError(
        f"NXdata {data_group.name!r} has no usable @signal dataset",
        format_name="nexus",
    )


def _axis_for_dimension(
    h5py,
    data_group,
    *,
    name: str,
    size: int,
    index: int,
) -> dict[str, Any]:
    """Return the coordinate of one signal dimension.

    ``"."`` (or a missing @axes entry) becomes an index coordinate. A stated
    axis must resolve to a one-dimensional numeric dataset of the right length;
    silently substituting an index would hide a malformed file.
    """
    if not name or name == INDEX_AXIS:
        return {
            "name": INDEX_LABEL,
            "dataset": None,
            "values": np.arange(size, dtype=np.float64),
            "unit": None,
            "label": INDEX_LABEL,
        }

    obj = _resolve(data_group, name)
    if not isinstance(obj, h5py.Dataset):
        raise FormatError(
            f"NXdata {data_group.name!r} axis {name!r} does not name a dataset",
            format_name="nexus",
        )
    values = _numeric_array(obj, role=f"axis {name!r}")
    if values.ndim != 1:
        raise FormatError(
            f"NXdata {data_group.name!r} axis {obj.name!r} is {values.ndim}-D; "
            "only one-dimensional axes are supported",
            format_name="nexus",
        )
    if values.size != size:
        raise FormatError(
            f"NXdata {data_group.name!r} axis {obj.name!r} has {values.size} points "
            f"but dimension {index} has {size}",
            format_name="nexus",
        )
    return {
        "name": name,
        "dataset": obj.name,
        "values": values,
        "unit": _text_attr(obj, UNITS_ATTRIBUTE),
        "label": name.rsplit("/", 1)[-1],
    }


def _numeric_array(dataset, *, role: str) -> np.ndarray:
    """Read a numeric dataset as float64, refusing unsupported or huge data."""
    if dataset.dtype.kind not in "fiu":
        raise FormatError(
            f"NeXus {role} dataset {dataset.name!r} has non-numeric dtype {dataset.dtype}",
            format_name="nexus",
        )
    if dataset.nbytes > MAX_DATASET_BYTES:
        raise FormatError(
            f"NeXus {role} dataset {dataset.name!r} is too large "
            f"({dataset.nbytes} bytes > {MAX_DATASET_BYTES}); "
            "the reader loads one dataset into memory",
            format_name="nexus",
        )
    values = np.asarray(dataset[()], dtype=np.float64)
    if values.size == 0:
        raise FormatError(
            f"NeXus {role} dataset {dataset.name!r} is empty",
            format_name="nexus",
        )
    return values


def _definition(h5py, entry) -> str | None:
    obj = entry.get(DEFINITION_DATASET)
    if not isinstance(obj, h5py.Dataset):
        return None
    return _dataset_text(obj)


def _entry_info(h5py, entry) -> dict[str, Any]:
    """Optional instrument/source/monochromator metadata."""
    instrument_group = entry.get(INSTRUMENT_GROUP)
    source_group = entry.get(SOURCE_GROUP)
    monochromator_group = entry.get(MONOCHROMATOR_GROUP)

    instrument = None
    if isinstance(instrument_group, h5py.Group):
        instrument = _dataset_text(instrument_group.get(NAME_DATASET))

    source = None
    if isinstance(source_group, h5py.Group):
        source = _dataset_text(source_group.get(TYPE_DATASET))

    monochromator: dict[str, Any] = {}
    if isinstance(monochromator_group, h5py.Group):
        for name, obj in monochromator_group.items():
            if isinstance(obj, h5py.Dataset):
                value = _dataset_scalar(obj)
                if value is not None:
                    monochromator[name] = value

    return {
        "instrument": instrument,
        "source": source,
        "monochromator": monochromator,
    }


def _dataset_scalar(obj) -> Any:
    try:
        value = obj[()]
    except (KeyError, OSError, ValueError):
        return None
    if isinstance(value, np.ndarray):
        if value.size != 1:
            return None
        value = value.reshape(-1)[0]
    if isinstance(value, (bytes, np.bytes_)):
        return _text(value)
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, (int, float, str)):
        return value
    return None


def _dataset_text(obj) -> str | None:
    if obj is None:
        return None
    try:
        value = obj[()]
    except (KeyError, OSError, ValueError):
        return None
    if isinstance(value, np.ndarray):
        if value.size == 0:
            return None
        value = value.reshape(-1)[0]
    return _text(value)


def _resolve(group, name: str):
    """Resolve an NXdata attribute name relative to the NXdata group.

    NeXus allows an axis outside the NXdata group; the name may be absolute
    (``/entry/energy``) or relative (``../energy``). h5py does not understand
    ``..`` in ``group[...]``, so the path is normalised first.
    """
    text = name.strip()
    if not text:
        return None
    if text.startswith("/"):
        target = posixpath.normpath(text)
    else:
        target = posixpath.normpath(posixpath.join(group.name, text))
    try:
        return group.file[target]
    except (KeyError, ValueError):
        return None


def _nx_class(obj) -> str | None:
    return _text_attr(obj, NX_CLASS)


def _text_attr(obj, key: str) -> str | None:
    try:
        value = obj.attrs.get(key)
    except (KeyError, OSError, ValueError):
        return None
    return _text(value)


def _text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, np.ndarray):
        if value.size == 0:
            return None
        if value.size > 1:
            return None
        value = value.reshape(-1)[0]
    if isinstance(value, (bytes, np.bytes_)):
        return bytes(value).decode("utf-8", errors="replace").strip() or None
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, str):
        return value.strip() or None
    return str(value).strip() or None


def _text_list(value: Any) -> list[str]:
    """Normalise a scalar or vector string attribute into a list."""
    if value is None:
        return []
    if isinstance(value, (str, bytes, np.bytes_)):
        text = _text(value)
        return [text] if text else []
    try:
        items = np.asarray(value).reshape(-1)
    except (TypeError, ValueError):
        return []
    result: list[str] = []
    for item in items:
        text = _text(item)
        if text:
            result.append(text)
    return result


def _is_signal_flag(dataset) -> bool:
    value = dataset.attrs.get(SIGNAL_ATTRIBUTE)
    if isinstance(value, np.ndarray):
        if value.size == 0:
            return False
        value = value.reshape(-1)[0]
    if isinstance(value, np.generic):
        value = value.item()
    return value in SIGNAL_FLAG_VALUES


def _is_descending(values: np.ndarray) -> bool:
    return values.size > 1 and bool(np.all(np.diff(values) < 0))
