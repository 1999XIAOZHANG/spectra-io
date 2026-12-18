"""Deterministic Renishaw WDF fixture generator."""

from __future__ import annotations

import math
import struct
from pathlib import Path

MAGIC = b"WDF1"
HEADER_SIZE = 512


def _block(name: bytes, payload: bytes) -> bytes:
    """One block: 4 byte name, uid, total size, payload."""
    size = 16 + len(payload)
    return name + struct.pack("<I", 0) + struct.pack("<Q", size) + payload


def build_wdf(
    *,
    n_spectra: int = 1,
    n_points: int = 256,
    first: float = 100.0,
    last: float = 1800.0,
    x_unit_code: int = 1,
    y_unit_code: int = 16,
    measurement_type: int = 1,
) -> bytes:
    """Build a minimal but valid Renishaw .wdf file."""
    header = bytearray(HEADER_SIZE)
    header[0:4] = MAGIC
    struct.pack_into("<I", header, 4, 0)
    struct.pack_into("<Q", header, 8, HEADER_SIZE)
    struct.pack_into("<I", header, 0x3C, n_points)
    struct.pack_into("<Q", header, 0x40, n_spectra)
    struct.pack_into("<Q", header, 0x48, n_spectra)
    struct.pack_into("<I", header, 0x50, 1)
    struct.pack_into("<I", header, 0x54, n_spectra)
    struct.pack_into("<I", header, 0x58, n_points)
    struct.pack_into("<I", header, 0x5C, 0)
    header[0x60:0x78] = b"WiRE\x00".ljust(0x78 - 0x60, b"\x00")
    struct.pack_into("<4H", header, 0x78, 4, 3, 0, 0)
    struct.pack_into("<I", header, 0x80, 1)
    struct.pack_into("<I", header, 0x84, measurement_type)
    struct.pack_into("<I", header, 0x98, 0)
    struct.pack_into("<f", header, 0x9C, 532.0)
    header[0xD0:0xF0] = b"synthetic\x00".ljust(0xF0 - 0xD0, b"\x00")
    header[0xF0:0x200] = b"synthetic wdf fixture\x00".ljust(0x200 - 0xF0, b"\x00")

    axis = []
    for index in range(n_points):
        axis.append(round(first + (last - first) * index / (n_points - 1), 6))

    payload = bytearray()
    for spectrum in range(n_spectra):
        for x in axis:
            peak = math.exp(-(((x - 1000.0) / 120.0) ** 2))
            payload += struct.pack("<f", peak * (1.0 + 0.05 * spectrum))

    data_block = _block(b"DATA", bytes(payload))
    xlist_payload = struct.pack("<2I", 1, x_unit_code) + struct.pack(f"<{n_points}f", *axis)
    xlist_block = _block(b"XLST", xlist_payload)
    ylist_block = _block(b"YLST", struct.pack("<2I", 2, y_unit_code))

    return bytes(header) + data_block + xlist_block + ylist_block


def generate_renishaw_wdf(path: Path | str) -> None:
    """Write a deterministic .wdf fixture."""
    Path(path).write_bytes(build_wdf())
