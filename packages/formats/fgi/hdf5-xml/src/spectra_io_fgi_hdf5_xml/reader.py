"""Read an FGI XML metadata file plus its HDF5 payload.

The XML sidecar is the entry point: it carries the measurement metadata and a
``<DataReference path="...">`` element pointing at a sibling HDF5 file. The
payload is mapped with the same heuristic used by the generic HDF5 reader: the
largest numeric block is the measurement, a one-dimensional numeric dataset of
matching length is its axis.

h5py is optional; without it the reader raises MissingExtraError, never
ImportError.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import numpy as np
from spectra_io import (
    ROLE_SAMPLE,
    Axis,
    Dataset,
    FormatError,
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
    MEASURE_NAMES,
    METADATA_TAG,
    REFERENCE_ATTRIBUTE,
    REFERENCE_TAG,
    ROOT_TAG,
    UNIT_ATTRIBUTES,
)


def read_fgi(path: Path | str) -> Dataset:
    """Read an FGI ``.xml`` + ``.h5`` pair into a Dataset."""
    path = Path(path)
    xml_metadata, data_path = _read_xml(path)
    h5py = _import_h5py()
    try:
        handle = h5py.File(data_path, "r")
    except OSError as exc:
        raise FormatError(
            f"could not open the FGI HDF5 payload {data_path.name}: {exc}",
            format_name="fgi-hdf5-xml",
        ) from exc
    try:
        signal, dataset_metadata = _map_payload(h5py, handle)
    finally:
        handle.close()

    metadata = Metadata(
        {
            "fgi.xml_path": str(path),
            "fgi.data_path": str(data_path),
            "fgi.xml": xml_metadata,
            **dataset_metadata,
        }
    )
    provenance = Provenance(
        format_name="fgi-hdf5-xml",
        producer="FGI",
        source_path=str(path),
        spec_revision="FGI XML sidecar + HDF5 payload",
        notes=(
            f"metadata sidecar: {path.name}",
            f"data payload: {data_path.name}",
        ),
    )
    return Dataset(signals=(signal,), metadata=metadata, provenance=provenance)


def _read_xml(path: Path) -> tuple[dict[str, Any], Path]:
    try:
        tree = ET.parse(path)
    except ET.ParseError as exc:
        raise FormatError(f"cannot parse FGI XML: {exc}", format_name="fgi-hdf5-xml") from exc
    root = tree.getroot()
    if _local_name(root.tag) != ROOT_TAG:
        raise FormatError(
            f"expected <{ROOT_TAG}> but found <{_local_name(root.tag)}>",
            format_name="fgi-hdf5-xml",
        )

    reference: ET.Element | None = None
    for element in root.iter():
        if _local_name(element.tag) == REFERENCE_TAG:
            reference = element
            break
    if reference is None:
        raise FormatError(
            f"<{ROOT_TAG}> has no <{REFERENCE_TAG}> child", format_name="fgi-hdf5-xml"
        )
    target = (reference.get(REFERENCE_ATTRIBUTE) or "").strip()
    if not target:
        raise FormatError(
            f"<{REFERENCE_TAG}> has no {REFERENCE_ATTRIBUTE!r} attribute",
            format_name="fgi-hdf5-xml",
        )
    data_path = Path(target)
    if not data_path.is_absolute():
        data_path = path.parent / data_path
    if not data_path.is_file():
        raise FormatError(
            f"HDF5 payload {data_path.name} referenced by the XML is missing",
            format_name="fgi-hdf5-xml",
        )

    xml_metadata = {
        "attributes": dict(root.attrib),
        "root": _local_name(root.tag),
    }
    for element in root:
        if _local_name(element.tag) == METADATA_TAG:
            xml_metadata["metadata"] = _collect_elements(element)
    return xml_metadata, data_path


def _collect_elements(element: ET.Element) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for child in element:
        name = _local_name(child.tag)
        if len(child) == 0:
            result[name] = _coerce(child.text)
        else:
            result[name] = _collect_elements(child)
    return result


def _local_name(tag: Any) -> str:
    text = str(tag)
    return text.rsplit("}", 1)[-1] if "}" in text else text


def _coerce(text: str | None) -> Any:
    if text is None:
        return None
    stripped = text.strip()
    try:
        return int(stripped)
    except ValueError:
        pass
    try:
        return float(stripped)
    except ValueError:
        return stripped


def _import_h5py():
    try:
        import h5py
    except ImportError as exc:
        raise MissingExtraError(
            f"FGI support needs h5py; {DEPENDENCY_HINT}",
            package=DEPENDENCY_PACKAGE,
            extra=EXTRA,
        ) from exc
    return h5py


def _map_payload(h5py, handle) -> tuple[Signal, dict[str, Any]]:
    datasets: dict[str, Any] = {}

    def collect(name: str, obj: Any) -> None:
        if isinstance(obj, h5py.Dataset):
            datasets[name] = obj

    handle.visititems(collect)
    if not datasets:
        raise FormatError("FGI HDF5 payload contains no datasets", format_name="fgi-hdf5-xml")

    arrays: dict[str, np.ndarray] = {}
    attributes: dict[str, dict[str, Any]] = {}
    for name in sorted(datasets):
        dataset = datasets[name]
        values = _numeric(dataset)
        if values is None:
            continue
        arrays[name] = values
        attributes[name] = _attributes(dataset.attrs)
    if not arrays:
        raise FormatError(
            "FGI HDF5 payload contains no numeric dataset", format_name="fgi-hdf5-xml"
        )

    measure_name = _choose_measure(arrays)
    measure = arrays[measure_name]
    axis_name = _choose_axis(arrays, measure.shape, exclude=measure_name)
    if axis_name is not None and len(arrays[axis_name]) > 1:
        axis_values = arrays[axis_name]
        axis_unit = _unit(attributes[axis_name])
    else:
        axis_name = None
        axis_values = np.arange(measure.shape[0], dtype=np.float64)
        axis_unit = None

    values, dim_axis = _orient(measure, axis_values.size)
    if dim_axis is None:
        axis_values = np.arange(values.shape[0], dtype=np.float64)
        axis_unit = None
    if axis_values.size > 1 and axis_values[0] > axis_values[-1]:
        axis_values = axis_values[::-1]
        values = np.flip(values, axis=0)

    x = Axis(axis_values, unit=axis_unit, label=axis_name)
    if values.ndim == 1:
        coords = {"x": x}
        dims = ("x",)
    else:
        coords = {
            "x": x,
            "series": Axis(np.arange(values.shape[1], dtype=np.float64), label="series"),
        }
        dims = ("x", "series")
    signal = Signal(values=values, dims=dims, coords=coords, axis_dim="x", role=ROLE_SAMPLE)

    metadata = {
        "fgi.x_dataset": axis_name,
        "fgi.y_dataset": measure_name,
        "fgi.hdf5_root_attributes": _attributes(handle.attrs),
        "fgi.hdf5_attributes": attributes,
        "fgi.datasets": sorted(datasets),
    }
    return signal, metadata


def _numeric(dataset) -> np.ndarray | None:
    if dataset.dtype.kind not in "iuf":
        return None
    if dataset.ndim < 1 or dataset.ndim > MAX_DIMS or dataset.size == 0:
        return None
    return np.asarray(dataset[()], dtype=np.float64)


def _attributes(attrs) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in attrs.items():
        if isinstance(value, bytes):
            result[key] = value.decode("utf-8", errors="replace")
        elif isinstance(value, np.ndarray):
            result[key] = value.tolist()
        elif isinstance(value, np.generic):
            result[key] = value.item()
        else:
            result[key] = value
    return result


def _choose_measure(arrays: dict[str, np.ndarray]) -> str:
    def key(name: str) -> tuple[int, int, str]:
        lowered = name.lower().rsplit("/", 1)[-1]
        preferred = 1 if any(part in lowered for part in MEASURE_NAMES) else 0
        return (preferred, int(arrays[name].size), name)

    return max(arrays, key=key)


def _choose_axis(
    arrays: dict[str, np.ndarray], shape: tuple[int, ...], *, exclude: str
) -> str | None:
    candidates = []
    for name, values in arrays.items():
        if name == exclude or values.ndim != 1:
            continue
        if values.size not in shape:
            continue
        lowered = name.lower().rsplit("/", 1)[-1]
        preferred = 1 if any(part in lowered for part in AXIS_NAMES) else 0
        candidates.append((preferred, values.size, name))
    if not candidates:
        return None
    return max(candidates)[2]


def _unit(attributes: dict[str, Any]) -> str | None:
    for key in UNIT_ATTRIBUTES:
        value = attributes.get(key)
        if isinstance(value, str) and value.strip():
            return AXIS_UNIT_HINTS.get(value.strip().lower(), value.strip())
    for key in AXIS_ATTRIBUTES:
        if attributes.get(key):
            return None
    return None


def _orient(values: np.ndarray, axis_length: int) -> tuple[np.ndarray, int | None]:
    """Move the axis dimension first and flatten trailing dimensions."""
    axis_index = None
    for index, size in enumerate(values.shape):
        if size == axis_length:
            axis_index = index
            break
    if axis_index is None:
        axis_index = 0 if values.ndim == 1 else None
    if axis_index is None:
        return values, None
    moved = np.moveaxis(values, axis_index, 0)
    if moved.ndim == 1:
        return moved, axis_index
    return moved.reshape(moved.shape[0], -1), axis_index
