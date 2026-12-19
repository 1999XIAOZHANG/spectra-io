"""Deterministic FOSS WinISI / ISIscan fixture generator."""

from __future__ import annotations

import math
import struct
from pathlib import Path

HEADER_BYTES = 0x380
SAMPLE_HEADER_BYTES = 256
CONSTITUENT_SLOTS = 32
ALIGNMENT = 128
TRAILER_ENTRY_BYTES = 16

#: Constituent names written into the 16 byte name slots.
CONSTITUENTS = ("Moisture", "Protein", "Oil")


def _text(value: str, length: int) -> bytes:
    return value.encode("latin-1")[:length].ljust(length, b"\x00")


def _spectrum(points: int, index: int, start: float, step: float) -> list[float]:
    values = []
    for point in range(points):
        wavelength = start + step * point
        peak = math.exp(-(((wavelength - (1002.0 + 2.0 * index)) / 3.0) ** 2))
        values.append(round(0.2 + 0.5 * peak, 6))
    return values


def build_winisi(
    *,
    file_type: int = 2,
    samples: int = 2,
    points: int = 6,
    start: float = 1000.0,
    step: float = 2.0,
    constituents: int = 2,
    model: str = "XDS RapidContent",
    instrument: int = 11,
    marker: str = "ISIscan",
    deleted: int = 0,
    with_trailer: bool = True,
    trailer_prefix: int | None = None,
) -> bytes:
    """Build a native WinISI container.

    ``file_type`` is 1 for spectra only and 2 for spectra plus constituents.
    ``deleted`` marks that many trailing samples as deleted. ``with_trailer``
    controls the trailing index; ``trailer_prefix`` keeps only that many bytes
    of it, which is how a truncated index is simulated.
    """
    header = bytearray(HEADER_BYTES)
    struct.pack_into("<H", header, 0x00, file_type)
    struct.pack_into("<H", header, 0x02, samples + deleted)
    struct.pack_into("<H", header, 0x04, deleted)
    struct.pack_into("<H", header, 0x06, points)
    struct.pack_into("<H", header, 0x08, constituents if file_type == 2 else 0)
    struct.pack_into("<H", header, 0x0A, 0x5000)
    struct.pack_into("<I", header, 0x0C, 1_700_000_000)
    header[0x12 : 0x12 + 71] = _text(f"{marker} synthetic calibration", 71)
    header[0x59 : 0x59 + 9] = _text("MASTER001", 9)
    struct.pack_into("<H", header, 0x62, 1)
    for term in range(9):
        struct.pack_into("<H", header, 0x64 + 2 * term, 0)
    struct.pack_into("<H", header, 0x80, instrument)
    header[0x82 : 0x82 + 21] = _text(model, 21)
    header[0x97 : 0x97 + 9] = _text("SN1234567", 9)
    struct.pack_into("<H", header, 0xA0, 1)
    struct.pack_into("<H", header, 0xA2, points)
    struct.pack_into("<H", header, 0xCA, 1)
    struct.pack_into("<f", header, 0xCC, start)
    struct.pack_into("<f", header, 0xE8, step)
    struct.pack_into("<f", header, 0x104, start + step * (points - 1))
    for slot, name in enumerate(CONSTITUENTS):
        offset = 0x180 + slot * 16
        header[offset : offset + 16] = _text(name, 16)

    padding = math.ceil(points * 4 / ALIGNMENT) * ALIGNMENT
    out = bytearray(header)
    trailer = bytearray()
    for index in range(samples + deleted):
        block = bytearray(SAMPLE_HEADER_BYTES)
        number = f"S{index + 1:04d}"
        block[0:13] = _text(number, 13)
        struct.pack_into("<H", block, 13, index + 1)
        block[15] = 1 if index >= samples else 0
        struct.pack_into("<H", block, 16, 0x5000)
        struct.pack_into("<H", block, 18, 100 + index)
        block[20:29] = _text("client", 9)
        block[29:79] = _text(f"id-{index + 1}", 50)
        block[180:212] = _text("operator", 32)
        struct.pack_into("<I", block, 214, 1_700_000_000 + index)

        spectrum = _spectrum(points, index, start, step)
        values = [0.0] * CONSTITUENT_SLOTS
        if file_type == 2:
            values[0] = round(12.5 + index, 4)
            values[1] = round(38.0 + 2 * index, 4)

        out += block
        out += struct.pack(f"<{points}f", *spectrum)
        out += b"\x00" * (padding - points * 4)
        out += struct.pack(f"<{CONSTITUENT_SLOTS}f", *values)

        entry = bytearray(TRAILER_ENTRY_BYTES)
        entry[0:13] = _text(number, 13)
        struct.pack_into("<H", entry, 13, index + 1)
        entry[15] = 1 if index >= samples else 0
        trailer += entry
    if not with_trailer:
        return bytes(out)
    out += trailer
    if trailer_prefix is not None:
        out = out[: len(out) - len(trailer) + trailer_prefix]
    return bytes(out)


def generate_foss_winisi(path: Path | str) -> None:
    """Write a deterministic spectra-only fixture in the native container."""
    Path(path).write_bytes(build_winisi(file_type=1, constituents=0))
