"""Deterministic Thermo GRAMS / SPC fixture generator."""

from __future__ import annotations

import math
import struct
from pathlib import Path

HEADER_SIZE = 512
SUBHEADER_SIZE = 32


def _cstr(text: str, length: int) -> bytes:
    raw = text.encode("latin-1", errors="replace")[:length]
    return raw + b"\x00" * (length - len(raw))


def _pack_date_int(year: int, month: int, day: int, hour: int, minute: int) -> int:
    return (year << 20) | (month << 16) | (day << 11) | (hour << 6) | minute


def build_spc(
    *,
    n_points: int = 256,
    first: float = 4000.0,
    last: float = 500.0,
    x_type: int = 1,
    y_type: int = 2,
    n_subfiles: int = 1,
    z_increment: float = 0.0,
    flags: int | None = None,
) -> bytes:
    """Build a valid new-format (0x4B) SPC file with float32 Y values."""
    if flags is None:
        flags = 0x04 if n_subfiles > 1 else 0x00
    header = bytearray(HEADER_SIZE)
    header[0] = flags
    header[1] = 0x4B
    header[2] = 4  # FT-IR
    header[3] = 0x80  # fexp = -128 -> IEEE float32
    struct.pack_into("<I", header, 4, n_points)
    struct.pack_into("<d", header, 8, first)
    struct.pack_into("<d", header, 16, last)
    struct.pack_into("<I", header, 24, n_subfiles)
    header[28] = x_type
    header[29] = y_type
    header[30] = 0
    header[31] = 0
    struct.pack_into("<I", header, 32, _pack_date_int(2024, 3, 17, 9, 30))
    header[36:45] = _cstr("4 cm-1", 9)
    header[45:54] = _cstr("synthetic", 9)
    struct.pack_into("<H", header, 54, 0)
    header[88:218] = _cstr("synthetic SPC fixture", 130)
    header[218:248] = _cstr("\x00Raman Intensity", 30)
    struct.pack_into("<I", header, 248, 0)  # flogoff
    struct.pack_into("<I", header, 252, 0)  # fmods
    header[256] = 0
    header[257] = 0
    struct.pack_into("<H", header, 258, 0)
    struct.pack_into("<f", header, 260, 1.0)
    header[264:312] = _cstr("synthetic method", 48)
    struct.pack_into("<f", header, 312, z_increment)
    struct.pack_into("<I", header, 316, 0)
    struct.pack_into("<f", header, 320, 0.0)
    header[324] = 0

    out = bytearray(header)
    for index in range(n_subfiles):
        sub = bytearray(SUBHEADER_SIZE)
        sub[0] = 0
        struct.pack_into("<b", sub, 1, -128)
        struct.pack_into("<H", sub, 2, index)
        struct.pack_into("<f", sub, 4, index * z_increment)
        struct.pack_into("<f", sub, 8, (index + 1) * z_increment)
        struct.pack_into("<f", sub, 12, 0.0)
        struct.pack_into("<I", sub, 16, 0)
        struct.pack_into("<I", sub, 20, 1)
        struct.pack_into("<f", sub, 24, 0.0)
        out += sub

        values = []
        for point in range(n_points):
            x = first + (last - first) * point / (n_points - 1)
            peak = math.exp(-(((x - 1600.0) / 120.0) ** 2))
            values.append(round(peak * (1.0 + 0.1 * index), 8))
        out += struct.pack(f"<{n_points}f", *values)

    return bytes(out)


def generate_thermo_grams(path: Path | str) -> None:
    """Write a deterministic SPC fixture."""
    Path(path).write_bytes(build_spc())
