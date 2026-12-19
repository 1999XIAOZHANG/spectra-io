"""Deterministic FOSS NSAS ``.DA`` / ``.CN`` fixture generator."""

from __future__ import annotations

import math
import struct
from pathlib import Path

HEADER_BYTES = 128
ALIGNMENT = 128

#: Observed geometries: points -> (wavelength start, wavelength end).
GEOMETRIES = {
    700: (1100, 2500),
    1050: (400, 2500),
    1700: (800, 1650),
    4200: (400, 2500),
}

CONSTITUENT_NAMES = ("Water", "Oil")


def _record_size(points: int) -> int:
    unpadded = HEADER_BYTES + 4 * points
    return -(-unpadded // ALIGNMENT) * ALIGNMENT


def _spectrum(points: int, index: int, start: int, end: int) -> list[float]:
    step = (end - start) / points
    values = []
    for point in range(points):
        wavelength = start + step * point
        peak = math.exp(-(((wavelength - (1800.0 + 40.0 * index)) / 180.0) ** 2))
        values.append(round(0.1 + 0.4 * peak, 6))
    return values


def build_da(
    *,
    samples: int = 2,
    points: int = 700,
    constituents: int = 0,
    instrument: int = 6500,
    sample_ids: tuple[str, ...] | None = None,
) -> bytes:
    """Build a ``.DA`` record sequence."""
    start, end = GEOMETRIES[points]
    stride = _record_size(points)
    out = bytearray()
    ids = sample_ids or tuple(f"BEER{index + 1:03d}" for index in range(samples))
    for index in range(samples):
        header = bytearray(HEADER_BYTES)
        struct.pack_into("<H", header, 0x00, instrument)
        struct.pack_into("<H", header, 0x02, index + 1)
        header[0x04:0x0E] = ids[index % len(ids)].encode("ascii")[:10].ljust(10, b"\x00")
        struct.pack_into("<H", header, 0x0E, points)
        struct.pack_into("<H", header, 0x10, start)
        struct.pack_into("<H", header, 0x12, end)
        struct.pack_into("<H", header, 0x14, 1)
        struct.pack_into("<H", header, 0x16, 0)
        struct.pack_into("<H", header, 0x1E, constituents)
        struct.pack_into("<6H", header, 0x40, 12, 11, 2026, 9, 30, 15)
        struct.pack_into("<H", header, 0x4C, 32)
        struct.pack_into("<H", header, 0x4E, 2026)
        struct.pack_into("<3f", header, 0x50, 21.5, 1.0, 0.5)

        spectrum = _spectrum(points, index, start, end)
        record = header + struct.pack(f"<{points}f", *spectrum)
        record += b"\x00" * (stride - len(record))
        out += record
    return bytes(out)


def build_cn(
    *,
    rows: int = 2,
    constituents: int = 2,
    names: tuple[str, ...] = CONSTITUENT_NAMES,
    padding: float = 0.0,
) -> bytes:
    """Build a ``.CN`` reference file for the matching ``.DA`` records.

    ``padding`` fills the slots beyond ``constituents``; a caller can use a
    non-finite value there to prove the reader ignores inactive slots.
    """
    header = bytearray(384)
    for slot, name in enumerate(names):
        offset = slot * 10
        header[offset : offset + 10] = name.encode("ascii")[:10].ljust(10, b"\x00")
    out = bytearray(header)
    for index in range(rows):
        values = [padding] * 32
        for slot in range(constituents):
            values[slot] = round(1.5 + slot * 0.25 + index, 4)
        out += struct.pack("<32f", *values)
    return bytes(out)


def generate_foss_nsas_da(path: Path | str) -> None:
    """Write a deterministic 700 point ``.DA`` fixture next to its ``.CN``."""
    path = Path(path)
    path.write_bytes(build_da(points=700, samples=2, constituents=2))
    path.with_suffix(".CN").write_bytes(build_cn(rows=2, constituents=2))
