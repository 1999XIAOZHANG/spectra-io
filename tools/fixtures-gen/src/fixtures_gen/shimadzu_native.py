"""Deterministic Shimadzu native ``.spc`` fixture generator."""

from __future__ import annotations

import math
import struct
from pathlib import Path

from .cfb import write_cfb

FLAT_HEADER_BYTES = 0x78


def _spectrum(points: int, index: int) -> list[float]:
    values = []
    for point in range(points):
        peak = math.exp(-(((point - (4 + index)) / 4.0) ** 2))
        values.append(round(0.05 + 0.8 * peak, 8))
    return values


def build_flat(
    *,
    points: int = 16,
    mode: int = 1,
    start: float = 190.0,
    stop: float = 1100.0,
    speed: int = 5,
    interval: int = 5,
) -> bytes:
    """Build an instrument "flat" ``.spc`` record."""
    header = bytearray(FLAT_HEADER_BYTES)
    struct.pack_into("<H", header, 0x00, 0)
    struct.pack_into("<H", header, 0x02, 2)
    struct.pack_into("<H", header, 0x04, mode)
    struct.pack_into("<H", header, 0x06, speed)
    struct.pack_into("<H", header, 0x08, interval)
    struct.pack_into("<f", header, 0x0A, stop)
    struct.pack_into("<f", header, 0x0E, start)
    struct.pack_into("<f", header, 0x12, 1.0)
    struct.pack_into("<f", header, 0x16, -0.005)
    header[0x64 : 0x64 + 9] = b"12:30:45\x00"
    header[0x6D : 0x6D + 9] = b"11/12/26\x00"
    struct.pack_into("<H", header, 0x76, points)
    return bytes(header) + struct.pack(f"<{points}f", *_spectrum(points, 0))


def build_ole(*, datasets: int = 1, points: int = 16, mode: int = 2) -> bytes:
    """Build a UVProbe OLE2 document with descending X arrays."""
    x = [1100.0 - 10.0 * index for index in range(points)]
    tree: dict = {
        "Contents": struct.pack("<I", 1),
        "DataStorageHeaderInfo": struct.pack("<I", 1),
        "NumberofSaved": struct.pack("<I", datasets),
    }
    for dataset in range(datasets):
        y = _spectrum(points, dataset)
        name = b"\x07RawData" + b"\x00" * 8 + struct.pack("<I", 0)
        tree[f"DataStorage{dataset}"] = {
            "DataSetGroup": {
                f"DataSet{dataset}": {
                    "DataSpectrumStorage": {
                        "Data": {
                            "X Data.1": struct.pack(f"<{points}d", *x),
                            "Y Data.1": struct.pack(f"<{points}d", *y),
                            "Data Header.1": struct.pack("<2I", points, mode),
                        }
                    },
                    "DataSetHeaderInfo": name,
                }
            }
        }
    return write_cfb(tree)


def generate_shimadzu_native(path: Path | str) -> None:
    """Write a deterministic flat ``.spc`` fixture."""
    Path(path).write_bytes(build_flat())
