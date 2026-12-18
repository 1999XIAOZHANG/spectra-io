"""Deterministic Shimadzu UVProbe fixture generator."""

from __future__ import annotations

import math
from pathlib import Path


def build_uvprobe(*, n_points: int = 32, n_samples: int = 2) -> str:
    """Build a UVProbe style ASCII export."""
    lines = [
        "Spectrum Data",
        "Wavelength_nm," + ",".join(f"sample_s{i:03d}" for i in range(n_samples)),
    ]
    for index in range(n_points):
        x = 200.0 + 5.0 * index
        cells = [f"{x:.4f}"]
        for sample in range(n_samples):
            value = math.exp(-(((x - 400.0) / 60.0) ** 2)) * (1.0 + 0.1 * sample)
            cells.append(f"{value:.8f}")
        lines.append(",".join(cells))
    return "\n".join(lines) + "\n"


def generate_shimadzu_uvprobe(path: Path | str) -> None:
    """Write a deterministic UVProbe fixture."""
    Path(path).write_text(build_uvprobe(), encoding="utf-8", newline="\n")
