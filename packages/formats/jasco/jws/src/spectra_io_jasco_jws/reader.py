"""Read JASCO .jws files (OLE2 compound documents)."""

from __future__ import annotations

import struct
from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance
from spectra_io.ole import CompoundFile

from .constants import (
    BASE_INFO_PATH,
    BASE_INFO_PATH_LENGTH,
    DATA_INFO_CHANNELS,
    DATA_INFO_FIRST_X,
    DATA_INFO_LAST_X,
    DATA_INFO_POINTS,
    INFO_HINTS,
    NM_MAX,
    NM_MIN,
    OLE_MAGIC,
    STREAM_BASE_INFO,
    STREAM_DATA_INFO,
    STREAM_Y_DATA,
)


def read_jws(path: Path | str) -> Dataset:
    """Read a .jws file into a Dataset."""
    path = Path(path)
    raw = path.read_bytes()
    if raw[:8] != OLE_MAGIC:
        raise FormatError(
            "not a JASCO .jws file: expected an OLE2 compound document",
            format_name="jasco-jws",
        )

    document = CompoundFile(raw, format_name="jasco-jws")

    data_info = document.read(STREAM_DATA_INFO)
    if data_info is None:
        raise FormatError(
            f"the .jws file has no {STREAM_DATA_INFO} stream",
            format_name="jasco-jws",
        )
    y_data = document.read(STREAM_Y_DATA)
    if y_data is None:
        raise FormatError(
            f"the .jws file has no {STREAM_Y_DATA} stream",
            format_name="jasco-jws",
        )
    base = document.read(STREAM_BASE_INFO) or b""
    hints: dict[str, str] = {}
    for name in INFO_HINTS:
        payload = document.read(name)
        if payload:
            hints[name] = payload.decode("utf-16-le", errors="replace")

    if len(data_info) < DATA_INFO_LAST_X + 8:
        raise FormatError("the DataInfo stream is truncated", format_name="jasco-jws")

    channels = struct.unpack_from("<I", data_info, DATA_INFO_CHANNELS)[0]
    points = struct.unpack_from("<I", data_info, DATA_INFO_POINTS)[0]
    first_x = struct.unpack_from("<d", data_info, DATA_INFO_FIRST_X)[0]
    last_x = struct.unpack_from("<d", data_info, DATA_INFO_LAST_X)[0]

    expected = channels * points * 4
    if len(y_data) < expected:
        raise FormatError(
            f"the Y-Data stream holds {len(y_data)} bytes but {expected} were expected",
            format_name="jasco-jws",
        )

    values = np.frombuffer(y_data[:expected], dtype="<f4").astype(np.float64)
    if channels > 1:
        y = values.reshape(channels, points).T
    else:
        y = values

    x = np.linspace(first_x, last_x, points) if points else np.zeros(0)

    unit = "nm" if NM_MIN <= min(first_x, last_x) and max(first_x, last_x) <= NM_MAX else "cm-1"

    metadata = Metadata()
    metadata["x.unit"] = unit
    metadata["jasco.channels"] = channels
    metadata["jasco.points"] = points
    if base:
        path_length = struct.unpack_from(">H", base, BASE_INFO_PATH_LENGTH)[0]
        raw_path = base[BASE_INFO_PATH : BASE_INFO_PATH + path_length]
        metadata["inst.path"] = raw_path.decode("utf-16-be", errors="replace").rstrip("\x00")
    for name, text in hints.items():
        cleaned = text.replace("\x00", "").strip()
        if cleaned:
            metadata[f"jasco.{name.lower()}"] = cleaned

    if y.size and y.ndim == 1 and len(y) > 1 and x[0] > x[-1]:
        x = x[::-1].copy()
        y = y[::-1].copy()
        metadata["x.reversed"] = True

    provenance = Provenance(
        format_name="jasco-jws",
        producer="JASCO",
        source_path=str(path),
        notes=("JASCO .jws measurement",),
    )

    return Dataset(
        x=Axis(x, unit=unit),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )
