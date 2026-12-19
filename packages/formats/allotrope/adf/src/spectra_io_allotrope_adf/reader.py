"""Read the data-cube subset of an Allotrope Data Format (ADF) document.

ADF is an HDF5 container with a semantic RDF description. This reader validates
the four required ADF groups, then turns every numeric dataset under
``/data-cubes/<cube>/measures`` into a signal. A one-dimensional numeric
dataset under the matching ``scales`` group becomes the independent variable
when its length matches a measure dimension; otherwise an index axis is used.

The RDF description is deliberately not decoded: the ontology mapping is wide,
and guessing it would silently mislabel data. Cube/measure/scale identifiers
and HDF5 attributes are preserved in metadata instead.

h5py is optional; without it the reader raises MissingExtraError.
"""

from __future__ import annotations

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
    AXIS_NAMES,
    AXIS_UNIT_HINTS,
    CUBES_GROUP,
    DEPENDENCY_HINT,
    DEPENDENCY_PACKAGE,
    EXTRA,
    HDF5_SIGNATURE,
    LABEL_ATTRIBUTES,
    MAX_DIMS,
    MEASURES_GROUP,
    REQUIRED_GROUPS,
    SCALES_GROUP,
    SIGNATURE_OFFSETS,
    UNIT_ATTRIBUTES,
)


def has_hdf5_signature(head: bytes) -> bool:
    """True when the HDF5 superblock sits at offset 0 or 512."""
    return any(
        head[offset : offset + len(HDF5_SIGNATURE)] == HDF5_SIGNATURE
        for offset in SIGNATURE_OFFSETS
    )


#: What h5py raises on a damaged container, beyond the open call.
HDF5_ERRORS = (OSError, RuntimeError, ValueError)


def read_adf(path: Path | str) -> Dataset:
    """Read an Allotrope ``.adf`` document into a Dataset."""
    path = Path(path)
    h5py = _import_h5py()
    try:
        handle = h5py.File(path, "r")
    except OSError as exc:
        raise FormatError(f"could not open ADF file: {exc}", format_name="allotrope-adf") from exc
    try:
        try:
            return _dataset_from_handle(h5py, handle, source_path=str(path))
        finally:
            handle.close()
    except FormatError:
        raise
    except HDF5_ERRORS as exc:
        raise FormatError(
            f"the ADF document is damaged and cannot be traversed: {exc}",
            format_name="allotrope-adf",
        ) from exc


def _import_h5py():
    try:
        import h5py
    except ImportError as exc:
        raise MissingExtraError(
            f"Allotrope ADF support needs h5py; {DEPENDENCY_HINT}",
            package=DEPENDENCY_PACKAGE,
            extra=EXTRA,
        ) from exc
    return h5py


def _dataset_from_handle(h5py, handle, *, source_path: str) -> Dataset:
    missing = [name for name in REQUIRED_GROUPS if name not in handle]
    if missing:
        raise FormatError(
            "not an ADF document: missing group(s) " + ", ".join(missing),
            format_name="allotrope-adf",
        )
    cubes_group = handle[CUBES_GROUP]
    cube_names = sorted(name for name in cubes_group if isinstance(cubes_group[name], h5py.Group))
    if not cube_names:
        raise FormatError("ADF document contains no data cube", format_name="allotrope-adf")

    signals: list[Signal] = []
    cube_metadata: list[dict[str, Any]] = []
    primary_index = 0
    primary_size = -1
    for cube_name in cube_names:
        cube = cubes_group[cube_name]
        measures = _numeric_datasets(h5py, cube[MEASURES_GROUP] if MEASURES_GROUP in cube else None)
        scales = _numeric_datasets(h5py, cube[SCALES_GROUP] if SCALES_GROUP in cube else None)
        cube_info: dict[str, Any] = {
            "id": cube_name,
            "attributes": _attributes(cube.attrs),
            "measures": [],
            "scales": [],
        }
        for scale_name, (scale_values, scale_attrs) in sorted(scales.items()):
            cube_info["scales"].append(
                {
                    "id": scale_name,
                    "size": int(scale_values.size),
                    "attributes": scale_attrs,
                    "unit": _unit(scale_attrs),
                }
            )
        if not measures:
            cube_metadata.append(cube_info)
            continue

        for measure_name, (measure, measure_attrs) in sorted(measures.items()):
            signal, axis_name, axis_attrs = _measure_signal(measure, scales)
            signals.append(signal)
            cube_info["measures"].append(
                {
                    "id": measure_name,
                    "shape": list(measure.shape),
                    "axis": axis_name,
                    "axis_attributes": axis_attrs,
                    "attributes": measure_attrs,
                    "unit": _unit(measure_attrs),
                }
            )
            if measure.size > primary_size:
                primary_size = int(measure.size)
                primary_index = len(signals) - 1
        cube_metadata.append(cube_info)

    if not signals:
        raise FormatError("ADF document contains no numeric measure", format_name="allotrope-adf")

    metadata = Metadata(
        {
            "adf.cubes": cube_metadata,
            "adf.required_groups": list(REQUIRED_GROUPS),
            "adf.data_description_datasets": _dataset_names(handle, "data-description"),
            "adf.data_package_datasets": _dataset_names(handle, "data-package"),
            "adf.named_graphs_datasets": _dataset_names(handle, "named-graphs"),
            "adf.rdf_decoded": False,
        }
    )
    provenance = Provenance(
        format_name="allotrope-adf",
        producer="Allotrope Foundation",
        source_path=source_path,
        spec_revision="ADF data cube (HDF5 mapping)",
        notes=(
            "data-cube subset only",
            "RDF description is preserved as dataset names but not decoded",
        ),
    )
    return Dataset.from_signals(
        signals, primary=primary_index, metadata=metadata, provenance=provenance
    )


def _numeric_datasets(h5py, group) -> dict[str, tuple[np.ndarray, dict[str, Any]]]:
    found: dict[str, tuple[np.ndarray, dict[str, Any]]] = {}
    if group is None:
        return found

    def collect(name: str, obj: Any) -> None:
        if not isinstance(obj, h5py.Dataset):
            return
        values = _numeric(obj)
        if values is None:
            return
        found[name] = (values, _attributes(obj.attrs))

    group.visititems(collect)
    return found


def _numeric(dataset) -> np.ndarray | None:
    if dataset.dtype.kind not in "iuf":
        return None
    if dataset.ndim < 1 or dataset.ndim > MAX_DIMS or dataset.size == 0:
        return None
    return np.asarray(dataset[()], dtype=np.float64)


def _measure_signal(
    measure: np.ndarray, scales: dict[str, tuple[np.ndarray, dict[str, Any]]]
) -> tuple[Signal, str | None, dict[str, Any]]:
    scale_name, scale_values, scale_attrs = _choose_scale(measure.shape, scales)
    if scale_values is not None:
        axis_values = scale_values
        unit = _unit(scale_attrs)
    else:
        axis_values = np.arange(measure.shape[0], dtype=np.float64)
        unit = None

    values, matched = _orient(measure, axis_values.size)
    if matched is None:
        axis_values = np.arange(values.shape[0], dtype=np.float64)
        unit = None
        scale_name = None
    if axis_values.size > 1 and axis_values[0] > axis_values[-1]:
        axis_values = axis_values[::-1]
        values = np.flip(values, axis=0)

    x = Axis(axis_values, unit=unit, label=scale_name)
    if values.ndim == 1:
        dims = ("x",)
        coords = {"x": x}
    else:
        dims = ("x", "series")
        coords = {
            "x": x,
            "series": Axis(np.arange(values.shape[1], dtype=np.float64), label="series"),
        }
    signal = Signal(values=values, dims=dims, coords=coords, axis_dim="x", role=ROLE_SAMPLE)
    return signal, scale_name, scale_attrs


def _choose_scale(
    shape: tuple[int, ...], scales: dict[str, tuple[np.ndarray, dict[str, Any]]]
) -> tuple[str | None, np.ndarray | None, dict[str, Any]]:
    candidates = []
    for name, (values, _attributes) in scales.items():
        if values.ndim != 1 or values.size not in shape:
            continue
        lowered = name.lower().rsplit("/", 1)[-1]
        preferred = 1 if any(part in lowered for part in AXIS_NAMES) else 0
        candidates.append((preferred, values.size, name))
    if not candidates:
        return None, None, {}
    name = max(candidates)[2]
    values, attributes = scales[name]
    return name, values, attributes


def _orient(values: np.ndarray, axis_length: int) -> tuple[np.ndarray, int | None]:
    matched = None
    for index, size in enumerate(values.shape):
        if size == axis_length:
            matched = index
            break
    if matched is None:
        if values.ndim != 1:
            return values, None
        matched = 0
    moved = np.moveaxis(values, matched, 0)
    if moved.ndim == 1:
        return moved, matched
    return moved.reshape(moved.shape[0], -1), matched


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


def _unit(attributes: dict[str, Any]) -> str | None:
    for key in UNIT_ATTRIBUTES:
        value = attributes.get(key)
        if isinstance(value, str) and value.strip():
            cleaned = value.strip()
            return AXIS_UNIT_HINTS.get(cleaned.lower(), cleaned)
    for key in LABEL_ATTRIBUTES:
        if attributes.get(key):
            return None
    return None


def _dataset_names(handle, group_name: str) -> list[str]:
    if group_name not in handle:
        return []
    names: list[str] = []

    def collect(name: str, obj: Any) -> None:
        if hasattr(obj, "shape"):
            names.append(name)

    handle[group_name].visititems(collect)
    return sorted(names)
