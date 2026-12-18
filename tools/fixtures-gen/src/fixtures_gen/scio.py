"""Deterministic Consumer Physics SCiO fixture generator."""

from __future__ import annotations

import math
from pathlib import Path


def build_scio(*, n_bands: int = 33, n_rows: int = 3) -> str:
    """Build a SCiO band export."""
    wavelengths = [740 + 10 * index for index in range(n_bands)]
    header = ",".join(f"band{value}" for value in wavelengths)
    lines = [header]
    for row in range(n_rows):
        values = []
        for value in wavelengths:
            reading = math.exp(-(((value - 900.0) / 40.0) ** 2)) * (1.0 + 0.05 * row)
            values.append(str(round(reading, 8)))
        lines.append(",".join(values))
    return "\n".join(lines) + "\n"


def generate_scio(path: Path | str) -> None:
    """Write a deterministic SCiO fixture."""
    Path(path).write_text(build_scio(), encoding="utf-8", newline="\n")
