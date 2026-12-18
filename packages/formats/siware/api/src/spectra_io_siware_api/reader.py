"""Read Si-Ware / Spectro API JSON and CSV exports."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance
from spectra_io.table import parse_axis_first_table

from .constants import (
    ABSORBANCE_KEY,
    CSV_MARKERS,
    DEFAULT_UNIT,
    EXTENSIONS,
    MEASUREMENT_KEY,
    PRODUCER,
    WAVELENGTHS_KEY,
)


def read_siware_api(path: Path | str) -> Dataset:
    """Read a Si-Ware API export into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_siware_api(text, source_path=str(path))


def parse_siware_api(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse a Si-Ware API JSON document or CSV stream."""
    if text.lstrip().startswith("{"):
        return _parse_json(text, source_path=source_path)
    return _parse_csv(text, source_path=source_path)


def _parse_json(text: str, *, source_path: str | None) -> Dataset:
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise FormatError(f"invalid Si-Ware JSON: {exc}", format_name="siware-api") from exc
    if not isinstance(payload, dict):
        raise FormatError("the Si-Ware payload is not an object", format_name="siware-api")

    measurement = payload.get(MEASUREMENT_KEY, payload)
    if not isinstance(measurement, dict):
        raise FormatError("measurement must be an object", format_name="siware-api")
    wavelengths = measurement.get(WAVELENGTHS_KEY)
    absorbance = measurement.get(ABSORBANCE_KEY)
    if not isinstance(wavelengths, list) or not isinstance(absorbance, list):
        raise FormatError(
            "the payload needs numeric wavelengths and absorbance arrays",
            format_name="siware-api",
        )
    if len(wavelengths) != len(absorbance):
        raise FormatError(
            "the wavelengths and absorbance arrays have different lengths",
            format_name="siware-api",
        )

    try:
        x = np.asarray([float(value) for value in wavelengths], dtype=np.float64)
        y = np.asarray([float(value) for value in absorbance], dtype=np.float64)
    except (TypeError, ValueError) as exc:
        raise FormatError(
            "the payload contains a non numeric value", format_name="siware-api"
        ) from exc

    unit = str(measurement.get("wavelength_units") or DEFAULT_UNIT)
    metadata = Metadata()
    metadata["x.unit"] = unit
    metadata["siware.variant"] = "api-json"
    metadata["siware.units_declared"] = bool(measurement.get("wavelength_units"))

    instrument = measurement.get("instrument")
    if isinstance(instrument, dict):
        for key, value in instrument.items():
            metadata[f"instrument.{key}"] = value
    for key in ("id", "measurement_id", "timestamp", "operator", "temperature", "humidity"):
        if key in measurement:
            metadata[f"siware.{key}"] = measurement[key]
    gps = measurement.get("gps")
    if isinstance(gps, dict):
        for key, value in gps.items():
            metadata[f"siware.gps.{key}"] = value

    predictions = measurement.get("predictions")
    if isinstance(predictions, dict):
        targets = {}
        for name, value in predictions.items():
            try:
                number = float(value)
            except (TypeError, ValueError):
                continue
            targets[str(name)] = number
            metadata[f"target.{name}"] = number
        if targets:
            metadata["targets"] = targets

    provenance = Provenance(
        format_name="siware-api",
        producer=PRODUCER,
        source_path=source_path,
        notes=("Si-Ware API single-measurement JSON",),
    )
    return Dataset(
        x=Axis(x, unit=unit, label="wavelength"),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _parse_csv(text: str, *, source_path: str | None) -> Dataset:
    table = parse_axis_first_table(text, format_name="siware-api")
    y = table.values
    if y.shape[1] == 1:
        y = y[:, 0]
    x = table.axis
    metadata = Metadata(table.metadata)
    metadata["siware.variant"] = "api-csv-stream"
    metadata["siware.columns"] = table.header[1:]
    metadata["x.unit"] = table.axis_unit
    provenance = Provenance(
        format_name="siware-api",
        producer=PRODUCER,
        source_path=source_path,
        notes=("Si-Ware API companion CSV stream",),
    )
    return Dataset(
        x=Axis(x, unit=table.axis_unit, label=table.axis_label),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like a Si-Ware API payload."""
    text = head.decode("utf-8", errors="replace")
    if suffix.lower() == ".json" or text.lstrip().startswith("{"):
        if MEASUREMENT_KEY in text and WAVELENGTHS_KEY in text and ABSORBANCE_KEY in text:
            return True
        try:
            payload = json.loads(text)
        except json.JSONDecodeError:
            return False
        return isinstance(payload, dict) and WAVELENGTHS_KEY in payload
    if suffix.lower() not in EXTENSIONS:
        return False
    lowered = text.lower()
    return any(marker in lowered for marker in CSV_MARKERS)
