"""Deterministic NumPy .npy fixture generator."""

from __future__ import annotations

import math
import struct
from pathlib import Path


def build_npy(*, n_points: int = 128) -> bytes:
    """Build a small .npy file holding one spectrum."""
    values = [
        round(math.exp(-(((400.0 + 4.0 * index - 1000.0) / 120.0) ** 2)), 8)
        for index in range(n_points)
    ]
    header = '{"descr": "<f8", "fortran_order": False, "shape": (' + str(n_points) + ",), }"
    padding = 64 - ((10 + len(header) + 1) % 64)
    if padding == 64:
        padding = 0
    total = len(header) + padding + 1
    prefix = (
        b"\x93NUMPY"
        + bytes((1, 0))
        + total.to_bytes(2, "little")
        + header.encode("latin-1")
        + b" " * padding
        + b"\n"
    )
    return prefix + b"".join(struct.pack("<d", value) for value in values)


def generate_npy(path: Path | str) -> None:
    """Write a deterministic .npy fixture."""
    Path(path).write_bytes(build_npy())
