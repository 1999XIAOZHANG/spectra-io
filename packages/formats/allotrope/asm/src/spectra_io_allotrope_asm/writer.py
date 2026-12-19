"""Write a Dataset as an Allotrope Simple Model (ASM) JSON document.

The Allotrope Simple Model is a JSON envelope for analytical results; the
spectrophotometry technique defines the field names used here. The writer emits
the envelope, one ``measurement document`` per series of the primary signal and
the spectrum data cube with a measure and a dimension array. Only field names
from the public vocabulary are used; the schema itself is never copied.
"""

from __future__ import annotations

import json
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any

import numpy as np
from spectra_io import Dataset, Signal

from .constants import (
    CONVERTER_NAME,
    DEFAULT_DIMENSION_NAME,
    DEFAULT_MEASURE_NAME,
    DEFAULT_UNIT,
    EXPERIMENT_TYPE,
    KEY_AGGREGATE_DOCUMENT,
    KEY_DATA_CUBE,
    KEY_DATA_SYSTEM,
    KEY_DEVICE,
    KEY_MANIFEST,
    KEY_MEASUREMENT,
    KEY_MEASUREMENT_AGGREGATE,
    KEY_SAMPLE,
    KEY_TFL,
    MANIFEST_URL,
    TECHNIQUE,
)


def write_asm(path: Path | str, dataset: Dataset) -> None:
    """Write a Dataset to ``path`` as an ASM JSON document."""
    path = Path(path)
    document = build_asm(dataset, source_name=path.name)
    path.write_text(
        json.dumps(document, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def build_asm(dataset: Dataset, *, source_name: str | None = None) -> dict[str, Any]:
    """Build the ASM document for a Dataset."""
    signal = dataset.primary
    axis = signal.x
    x_unit = axis.unit or DEFAULT_UNIT
    dimension_name = axis.label or DEFAULT_DIMENSION_NAME
    measure_name = str(dataset.metadata.get("y.label") or signal.name or DEFAULT_MEASURE_NAME)
    measure_unit = str(dataset.metadata.get("y.unit") or DEFAULT_UNIT)

    measurements = [
        _measurement(
            index=index,
            signal=signal,
            measure_name=measure_name,
            measure_unit=measure_unit,
            dimension_name=dimension_name,
            x_unit=x_unit,
            metadata=dataset.metadata,
        )
        for index in range(signal.to_2d().shape[1])
    ]

    aggregate: dict[str, Any] = {KEY_MEASUREMENT: measurements}
    aggregate[KEY_DATA_SYSTEM] = _data_system(source_name)

    return {
        KEY_MANIFEST: MANIFEST_URL,
        KEY_AGGREGATE_DOCUMENT: {
            KEY_TFL: TECHNIQUE,
            KEY_MEASUREMENT_AGGREGATE: aggregate,
        },
    }


def _measurement(
    *,
    index: int,
    signal: Signal,
    measure_name: str,
    measure_unit: str,
    dimension_name: str,
    x_unit: str,
    metadata: Any,
) -> dict[str, Any]:
    """One measurement document for one series of the signal."""
    x_values, y_values = signal.series(index)

    document: dict[str, Any] = {
        "measurement identifier": f"measurement-{index + 1}",
        "experiment type": EXPERIMENT_TYPE,
    }

    sample = _sample(metadata, index)
    if sample:
        document[KEY_SAMPLE] = sample
    device = _device(metadata)
    if device:
        document[KEY_DEVICE] = device

    document[KEY_DATA_CUBE] = {
        "measures": [
            {
                "name": measure_name,
                "unit": measure_unit,
                "values": [float(value) for value in np.asarray(y_values).ravel()],
            }
        ],
        "dimensions": [
            {
                "name": dimension_name,
                "unit": x_unit,
                "values": [float(value) for value in np.asarray(x_values).ravel()],
            }
        ],
    }
    return document


def _sample(metadata: Any, index: int) -> dict[str, Any]:
    """Sample document, from the dataset metadata when it carries one."""
    identifier = metadata.get("sample.id") or metadata.get("sample.name")
    if not identifier:
        return {}
    sample: dict[str, Any] = {"sample identifier": str(identifier)}
    name = metadata.get("sample.name")
    if name:
        sample["sample name"] = str(name)
    return sample


def _device(metadata: Any) -> dict[str, Any]:
    """Device system document, from the dataset metadata when it carries one."""
    device: dict[str, Any] = {}
    fields = {
        "acq.instrument.manufacturer": "product manufacturer",
        "acq.instrument.model": "model number",
        "acq.instrument.serial": "equipment serial number",
    }
    for key, asm_key in fields.items():
        value = metadata.get(key)
        if value:
            device[asm_key] = str(value)
    return device


def _data_system(source_name: str | None) -> dict[str, Any]:
    """Data system document describing the conversion."""
    document: dict[str, Any] = {
        "ASM converter name": CONVERTER_NAME,
        "ASM converter version": _converter_version(),
    }
    if source_name:
        document["file name"] = source_name
    return document


def _converter_version() -> str:
    """Installed spectra-io version, or ``unknown`` outside an installed tree."""
    try:
        return version("spectra-io-core")
    except PackageNotFoundError:  # pragma: no cover - source checkouts only
        return "unknown"


__all__ = ["build_asm", "write_asm"]
