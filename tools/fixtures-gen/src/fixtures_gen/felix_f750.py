"""Deterministic Felix F-750 DataViewer CSV fixture generator."""

from __future__ import annotations

import math
from pathlib import Path


def build_felix_f750(*, n_points: int = 24, n_samples: int = 6) -> str:
    """Build a DataViewer wide absorbance CSV."""
    wavelengths = [285.0 + 3.0 * index for index in range(n_points)]
    lines = [
        "F-750 DataViewer export",
        "Set,Season,Region,Date,Type,Cultivar,Pop,Temp,DM,"
        + ",".join(f"{value:.0f}" for value in wavelengths),
    ]
    for sample in range(n_samples):
        values = []
        for wavelength in wavelengths:
            peak = math.exp(-(((wavelength - 600.0) / 70.0) ** 2))
            values.append(f"{0.05 + 0.8 * peak + 0.01 * sample:.8f}")
        lines.append(
            f"{sample + 1},2026,CA,2026-01-{sample + 1:02d},Mango,Keitt,"
            f"{5 + sample},21.5,{14.0 + 0.4 * sample:.3f}," + ",".join(values)
        )
    return "\n".join(lines) + "\n"


def generate_felix_f750(path: Path | str) -> None:
    """Write a deterministic F-750 fixture."""
    Path(path).write_text(build_felix_f750(), encoding="utf-8", newline="\n")
