"""Deterministic axis-first spectral table fixture generator."""

from __future__ import annotations

import math
from pathlib import Path


def build_table(*, n_points: int = 32, unit: str = "nm") -> str:
    """Build a small axis-first table with a preamble."""
    lines = [
        "; exported by a bench instrument",
        "First Column: X",
        f"X Units: {unit}",
        f"Wavelength_{unit},absorbance,reflectance",
    ]
    for index in range(n_points):
        x = 740.0 + (1070.0 - 740.0) * index / (n_points - 1)
        absorbance = round(math.exp(-(((x - 900.0) / 60.0) ** 2)), 8)
        reflectance = round(1.0 - absorbance, 8)
        lines.append(f"{round(x, 4)},{absorbance},{reflectance}")
    return "\n".join(lines) + "\n"


def generate_spectral_table(path: Path | str) -> None:
    """Write a deterministic axis-first table fixture."""
    Path(path).write_text(build_table(), encoding="utf-8", newline="\n")
