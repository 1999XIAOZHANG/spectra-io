"""Read Agilent UV-Probe .kin files (OLE2 compound documents)."""

from __future__ import annotations

import re
import struct
from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance
from spectra_io.ole import CompoundFile

from .constants import (
    MEASURING_MODES,
    SPECTRUM_PREFIX,
    STREAM_HEADER,
    STREAM_HEADER_INFO,
    STREAM_HISTORY,
    STREAM_X,
    STREAM_Y,
    X_UNIT,
)

#: The storage path prefix of every data set.
STORAGE_PATTERN = r"DataStorage(\d+)/DataSetGroup/DataSet(\d+)/"


def read_uvprobe(path: Path | str) -> Dataset:
    """Read a .kin file into a Dataset."""
    path = Path(path)
    document = CompoundFile(path.read_bytes(), format_name="agilent-uvprobe")
    streams = document.streams()

    datasets: dict[tuple[int, int], dict[str, bytes]] = {}
    extras: dict[tuple[int, int], dict[str, bytes]] = {}
    for full_path, payload in streams.items():
        location = _locate(full_path)
        if location is None:
            continue
        storage, dataset, name = location
        key = (storage, dataset)
        if SPECTRUM_PREFIX in full_path:
            datasets.setdefault(key, {})[name] = payload
        else:
            extras.setdefault(key, {})[name] = payload

    if not datasets:
        raise FormatError(
            "the .kin file holds no readable data set",
            format_name="agilent-uvprobe",
        )

    x_values: list[np.ndarray] = []
    y_values: list[np.ndarray] = []
    modes: list[int | None] = []
    counts: list[int] = []

    for key in sorted(datasets):
        block = datasets[key]
        x = _doubles(block.get(STREAM_X))
        y = _doubles(block.get(STREAM_Y))
        header = block.get(STREAM_HEADER)
        declared = 0
        mode = None
        if header is not None and len(header) >= 8:
            declared, mode = struct.unpack_from("<2I", header, 0)
        count = min(len(x), len(y))
        if declared:
            count = min(count, declared)
        if count == 0:
            continue
        x = x[:count]
        y = y[:count]
        order = np.argsort(x, kind="stable")
        x_values.append(x[order])
        y_values.append(y[order])
        modes.append(mode)
        counts.append(count)

    if not x_values:
        raise FormatError(
            "the .kin file holds no spectrum data",
            format_name="agilent-uvprobe",
        )

    shortest = min(array.size for array in x_values)
    x_values = [array[:shortest] for array in x_values]
    y_values = [array[:shortest] for array in y_values]

    x = x_values[0]
    y = y_values[0] if len(y_values) == 1 else np.column_stack(y_values)

    mode = modes[0] if modes else None
    label, unit = MEASURING_MODES.get(mode, ("intensity", ""))

    metadata = Metadata()
    metadata["uvprobe.measuring_mode"] = label
    metadata["uvprobe.number_points"] = counts[0] if counts else 0
    metadata["uvprobe.dataset_count"] = len(x_values)
    metadata["x.unit"] = X_UNIT
    if unit:
        metadata["y.unit"] = unit

    for key, streams_map in extras.items():
        info = streams_map.get(STREAM_HEADER_INFO)
        if info:
            metadata[f"uvprobe.header_info.{key[1]}"] = _printable(info)
        history = streams_map.get(STREAM_HISTORY)
        if history:
            metadata[f"uvprobe.history.{key[1]}"] = _printable(history)

    provenance = Provenance(
        format_name="agilent-uvprobe",
        producer="Agilent UV-Probe",
        source_path=str(path),
        notes=("Agilent UV-Probe OLE document",),
    )

    return Dataset(
        x=Axis(x, unit=X_UNIT, label="wavelength"),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _locate(path: str) -> tuple[int, int, str] | None:
    """The storage number, data set number and stream name of a path."""
    trimmed = path[:-1] if path.endswith("/") else path
    head, separator, name = trimmed.rpartition("/")
    if not separator:
        return None
    match = re.match(STORAGE_PATTERN, head + "/")
    if not match:
        return None
    return int(match.group(1)), int(match.group(2)), name


def _doubles(payload: bytes | None) -> np.ndarray:
    """Read little endian float64 values."""
    if not payload:
        return np.zeros(0, dtype=np.float64)
    count = len(payload) // 8
    return np.frombuffer(payload, dtype="<f8", count=count).astype(np.float64)


def _printable(payload: bytes) -> str:
    """Keep the readable part of a serialised metadata stream."""
    text = payload.decode("utf-16-le", errors="ignore")
    kept = "".join(char for char in text if char.isprintable())
    return " ".join(kept.split())
