"""Deterministic ASD FieldSpec fixture generator."""

from __future__ import annotations

import math
import struct
from pathlib import Path

HEADER_FORMAT = (
    "<157s 18s B B b b l b l f f b b b b b H 128s 56s L h h H H f f f f "
    "h b 4b H H H b L H H H H f f 27s 5b"
)


def _bstr(value: str = "") -> bytes:
    encoded = value.encode("utf-8")
    return struct.pack("<h", len(encoded)) + encoded


def _spectrum(channels: int, index: int) -> list[float]:
    values = []
    for channel in range(channels):
        x = 400.0 + channel
        peak = math.exp(-(((x - (700.0 + 40.0 * index)) / 100.0) ** 2))
        values.append(round(peak, 8))
    return values


def _header(version: int, channels: int) -> bytes:
    file_version = {1: 0x10, 6: 0x60, 7: 0x70, 8: 0x80}.get(version, 0x70)
    when = struct.pack("<9h", 0, 0, 12, 1, 0, 126, 4, 1, 0)
    values = (
        b"synthetic ASD spectrum",
        when,
        0x10,
        file_version,
        0,
        0,
        0,
        1,
        0,
        400.0,
        1.0,
        2,
        0,
        0,
        0,
        0,
        channels,
        b"\x00" * 128,
        b"\x00" * 56,
        1000,
        0,
        0,
        1 if version >= 7 else 0,
        1234,
        0.0,
        0.0,
        0.0,
        0.0,
        16,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        0,
        1,
        4,
        0,
        0,
        0,
        0,
        0.0,
        0.0,
        b"\x00" * 27,
        0,
        0,
        0,
        0,
        0,
    )
    return struct.pack(HEADER_FORMAT, *values)


def build_asd(*, version: int = 7, channels: int = 16) -> bytes:
    """Build an ASD binary file for one of revisions 1, 6, 7 or 8."""
    if version not in {1, 6, 7, 8}:
        raise ValueError(f"unsupported ASD revision {version}")
    tag = b"ASD" if version == 1 else f"as{version}".encode("ascii")
    out = bytearray(tag + _header(version, channels))
    out += struct.pack(f"<{channels}d", *_spectrum(channels, 0))
    if version >= 2:
        out += struct.pack("<h", 1)
        out += struct.pack("<d d", 0.0, 0.0)
        out += _bstr("white reference")
        out += struct.pack(f"<{channels}d", *_spectrum(channels, 1))
    if version >= 6:
        out += b"\x00\x00"
        for _ in range(21):
            out += _bstr()
        out += struct.pack("<H", 0)
        out += b"\x00\x00"
        out += b"\x00\x00"
        out += struct.pack("<h", 0)
        out += b"\x00" * 4
    if version >= 7:
        out += b"\x01"
        out += struct.pack("<b 20s i h h", 0, b"ABS", 1000, 0, 0)
        out += struct.pack(f"<{channels}d", *_spectrum(channels, 2))
    return bytes(out)


def generate_asd(path: Path | str) -> None:
    """Write a deterministic ASD revision 7 fixture."""
    Path(path).write_bytes(build_asd())
