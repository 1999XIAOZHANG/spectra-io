"""Deterministic Agilent UV-Probe fixture generator."""

from __future__ import annotations

import math
import struct
from pathlib import Path

from .cfb import write_cfb


def build_kin(*, n_datasets: int = 2, n_points: int = 64, mode: int = 2) -> bytes:
    """Build an OLE2 UV-Probe document with a few datasets."""
    tree: dict = {}
    for dataset in range(n_datasets):
        x = [200.0 + 5.0 * index for index in range(n_points)]
        y = [
            round(math.exp(-(((value - 400.0) / 80.0) ** 2)) * (1.0 + 0.05 * dataset), 8)
            for value in x
        ]
        tree[f"DataStorage{dataset}"] = {
            "DataSetGroup": {
                f"DataSet{dataset}": {
                    "DataSpectrumStorage": {
                        "Data": {
                            "X Data.1": struct.pack(f"<{n_points}d", *x),
                            "Y Data.1": struct.pack(f"<{n_points}d", *y),
                            "Data Header.1": struct.pack("<2I", n_points, mode),
                        }
                    }
                }
            }
        }
    return write_cfb(tree)


def generate_agilent_uvprobe(path: Path | str) -> None:
    """Write a deterministic .kin fixture."""
    Path(path).write_bytes(build_kin())
