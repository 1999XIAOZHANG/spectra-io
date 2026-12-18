"""Deterministic The Unscrambler CSV fixture generator."""

from __future__ import annotations

import math
from pathlib import Path


def build_unscrambler(*, n_points: int = 24, n_samples: int = 6) -> str:
    """Build an Unscrambler CSV export."""
    wavelengths = [1100.0 + 25.0 * index for index in range(n_points)]
    lines = [
        "The Unscrambler export",
        "Title: NIR calibration set",
        "Sample," + ",".join(f"{value:.1f}" for value in wavelengths),
    ]
    for sample in range(n_samples):
        values = []
        for wavelength in wavelengths:
            peak = math.exp(-(((wavelength - 1450.0) / 120.0) ** 2))
            values.append(f"{0.1 + 0.6 * peak + 0.02 * sample:.8f}")
        lines.append(f"sample_{sample + 1:03d}," + ",".join(values))
    return "\n".join(lines) + "\n"


def generate_unscrambler(path: Path | str) -> None:
    """Write a deterministic Unscrambler fixture."""
    Path(path).write_text(build_unscrambler(), encoding="utf-8", newline="\n")
