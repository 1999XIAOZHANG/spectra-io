"""Deterministic VIAVI MicroNIR ``.sam`` fixture generator.

The generator writes the same .NET ``BinaryWriter`` primitives the container
uses: 7-bit-length-prefixed strings, little-endian integers, a 100 ns tick
timestamp, and the two ``float64`` arrays.
"""

from __future__ import annotations

import datetime
import math
import struct
from pathlib import Path

#: Deterministic acquisition time of every generated sample.
TIMESTAMP = datetime.datetime(2026, 12, 19, 10, 0, 0, tzinfo=datetime.timezone.utc)

#: Absorbance bands, in nanometres.
BANDS = ((1200.0, 30.0, 0.9), (1450.0, 40.0, 0.6))

#: Default wavelength endpoints of a MicroNIR 1700.
FIRST_WAVELENGTH = 908.1
LAST_WAVELENGTH = 1676.2


def _varint(value: int) -> bytes:
    out = bytearray()
    while True:
        chunk = value & 0x7F
        value >>= 7
        out.append(chunk | (0x80 if value else 0))
        if not value:
            return bytes(out)


def _string(value: str) -> bytes:
    raw = value.encode("utf-8")
    return _varint(len(raw)) + raw


def _ticks(moment: datetime.datetime) -> int:
    epoch = datetime.datetime(1, 1, 1, tzinfo=datetime.timezone.utc)
    return int((moment - epoch).total_seconds() * 10_000_000)


def wavelengths(count: int) -> list[float]:
    step = (LAST_WAVELENGTH - FIRST_WAVELENGTH) / (count - 1)
    return [FIRST_WAVELENGTH + step * index for index in range(count)]


def absorbance(axis: list[float]) -> list[float]:
    values = []
    for value in axis:
        total = 0.05
        for centre, width, height in BANDS:
            total += height * math.exp(-0.5 * ((value - centre) / width) ** 2)
        values.append(round(total, 6))
    return values


def single_beam(count: int) -> list[float]:
    return [
        round(52000.0 + 4000.0 * math.cos(index / 9.0) + 35.0 * index, 3) for index in range(count)
    ]


def build_sam(
    *,
    channels: int = 125,
    raw_pixels: int = 128,
    sample_name: str = "SYNTHETIC-SAM",
    instrument_serial: str = "SN-0001",
    model: int = 1700,
) -> bytes:
    """Build one deterministic MicroNIR container."""
    axis = wavelengths(channels)
    header = b"".join(
        [
            _string("MNIR"),
            _string("3.1.0.0"),
            struct.pack("<i", 1),
            struct.pack("<i", channels),
            struct.pack("<i", raw_pixels),
            struct.pack("<i", 0),
            struct.pack("<i", model),
            _string(sample_name),
            _string(""),
            _string(instrument_serial),
            struct.pack("<d", 25.0),
            struct.pack("<d", axis[0]),
            struct.pack("<d", axis[-1]),
            struct.pack("<q", _ticks(TIMESTAMP)),
            struct.pack("<f", 10.0),
            _string("spectra-io"),
        ]
    )
    body = struct.pack(f"<{channels}d", *absorbance(axis))
    body += struct.pack(f"<{raw_pixels}d", *single_beam(raw_pixels))
    return header + body


def generate_viavi_micronir_sam(path: Path | str) -> None:
    """Write a deterministic MicroNIR ``.sam`` fixture."""
    Path(path).write_bytes(build_sam())
