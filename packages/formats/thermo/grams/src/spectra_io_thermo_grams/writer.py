"""Write Thermo Fisher GRAMS / SPC files (new format, 0x4B)."""

from __future__ import annotations

import struct
from pathlib import Path

import numpy as np
from spectra_io import Dataset

from .constants import (
    HEADER_SIZE,
    SUBHEADER_SIZE,
    TMULTI,
    VERSION_NEW_LITTLE_ENDIAN,
)

#: X unit code for every unit the reader understands.
X_UNIT_CODES = {
    "cm-1": 1,
    "um": 2,
    "nm": 3,
    "s": 4,
    "min": 5,
    "hz": 6,
    "khz": 7,
    "mhz": 8,
    "m/z": 9,
    "ppm": 10,
    "ev": 14,
    "points": 22,
}

#: Y unit code for every unit the reader understands.
Y_UNIT_CODES = {
    "arbitrary": 0,
    "intensity": 12,
    "absorbance": 2,
    "kubelka-munk": 3,
    "counts": 4,
    "v": 5,
    "%": 11,
    "relative intensity": 13,
    "energy": 14,
    "degrees": 6,
    "degrees c": 20,
    "degrees k": 21,
    "index": 22,
    "extinction": 23,
    "transmittance": 128,
    "reflectance": 129,
    "raman intensity": 131,
}


def write_spc(path: Path | str, dataset: Dataset) -> None:
    """Write a dataset as an SPC file."""
    Path(path).write_bytes(render_spc(dataset))


def render_spc(dataset: Dataset) -> bytes:
    """Build the bytes of an SPC file."""
    x = np.asarray(dataset.x.values, dtype=np.float64)
    values = dataset.to_2d()
    n_series = dataset.n_series
    n_points = x.size

    flags = TMULTI if n_series > 1 else 0x00
    header = bytearray(HEADER_SIZE)
    header[0] = flags
    header[1] = VERSION_NEW_LITTLE_ENDIAN
    header[2] = 0  # general experiment
    header[3] = 0x80  # fexp = -128 -> IEEE float32
    struct.pack_into("<I", header, 4, n_points)
    struct.pack_into("<d", header, 8, float(x[0]) if n_points else 0.0)
    struct.pack_into("<d", header, 16, float(x[-1]) if n_points else 0.0)
    struct.pack_into("<I", header, 24, n_series)
    header[28] = X_UNIT_CODES.get(_normalise(dataset.x.unit), 0)
    header[29] = Y_UNIT_CODES.get(_normalise(dataset.metadata.get("y.unit")), 0)
    header[30] = 0
    header[31] = 0
    struct.pack_into("<I", header, 32, _pack_date(dataset.metadata.get("acq.datetime")))
    header[36:45] = _cstr(str(dataset.metadata.get("acq.resolution", "")), 9)
    header[45:54] = _cstr(str(dataset.metadata.get("acq.source", "")), 9)
    struct.pack_into("<H", header, 54, 0)
    header[88:218] = _cstr(str(dataset.metadata.get("title", "")), 130)
    labels = _labels(dataset)
    header[218:248] = _cstr(labels, 30)
    struct.pack_into("<I", header, 248, 0)  # flogoff
    struct.pack_into("<I", header, 252, 0)  # fmods
    header[256] = 0
    header[257] = 0
    struct.pack_into("<H", header, 258, 0)
    struct.pack_into("<f", header, 260, 1.0)
    header[264:312] = _cstr(str(dataset.metadata.get("acq.method", "")), 48)
    struct.pack_into("<f", header, 312, 0.0)
    struct.pack_into("<I", header, 316, 0)
    struct.pack_into("<f", header, 320, 0.0)
    header[324] = 0

    out = bytearray(header)
    z_values = dataset.z.values if dataset.z is not None else None
    for index in range(n_series):
        sub = bytearray(SUBHEADER_SIZE)
        sub[0] = 0
        struct.pack_into("<b", sub, 1, -128)
        struct.pack_into("<H", sub, 2, index)
        if z_values is not None and z_values.size > index:
            struct.pack_into("<f", sub, 4, float(z_values[index]))
            struct.pack_into("<f", sub, 8, float(z_values[index]))
        struct.pack_into("<f", sub, 12, 0.0)
        struct.pack_into("<I", sub, 16, 0)
        struct.pack_into("<I", sub, 20, 1)
        struct.pack_into("<f", sub, 24, 0.0)
        out += sub
        out += np.asarray(values[:, index], dtype="<f4").tobytes()

    return bytes(out)


def _labels(dataset: Dataset) -> str:
    """Build the three NUL separated axis labels."""
    parts = [
        str(dataset.metadata.get("x.label", "") or ""),
        str(dataset.metadata.get("y.label", "") or ""),
        "",
    ]
    return "\x00".join(parts)


def _normalise(unit: object) -> str:
    """Normalise a unit string so it can be looked up."""
    if not isinstance(unit, str):
        return ""
    return unit.strip().lower()


def _cstr(text: str, length: int) -> bytes:
    """Encode a fixed size, NUL padded text field."""
    raw = text.encode("latin-1", errors="replace")[:length]
    return raw + b"\x00" * (length - len(raw))


def _pack_date(value: object) -> int:
    """Pack an ISO timestamp into the SPC date field."""
    if not isinstance(value, str) or "T" not in value:
        return 0
    date_part, _, time_part = value.partition("T")
    pieces = date_part.split("-")
    if len(pieces) != 3:
        return 0
    try:
        year, month, day = (int(piece) for piece in pieces)
        clock = time_part.split(":")
        hour = int(clock[0]) if clock else 0
        minute = int(clock[1]) if len(clock) > 1 else 0
    except ValueError:
        return 0
    if not 1 <= month <= 12:
        return 0
    return (year << 20) | (month << 16) | (day << 11) | (hour << 6) | minute
