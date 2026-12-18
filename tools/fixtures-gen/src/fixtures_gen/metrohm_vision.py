"""Deterministic Metrohm Vision Air CSV fixture generator."""

from __future__ import annotations

import math
from pathlib import Path


def build_metrohm_vision(*, n_points: int = 32, n_samples: int = 8) -> str:
    """Build a Vision Air wide CSV matrix."""
    wavelengths = [1100.0 + 45.0 * index for index in range(n_points)]
    lines = [
        "Metrohm Vision Air export",
        "Title: calibration set",
        "Instrument: XDS RapidLiquid",
        "Sample,protein,moisture,fat," + ",".join(f"{value:.1f}" for value in wavelengths),
    ]
    for sample in range(n_samples):
        values = []
        for wavelength in wavelengths:
            peak = math.exp(-(((wavelength - 1500.0) / 160.0) ** 2))
            values.append(f"{0.12 + 0.6 * peak + 0.01 * sample:.8f}")
        lines.append(
            f"sample_{sample + 1:03d},{12.0 + 0.5 * sample:.3f},"
            f"{9.0 + 0.2 * sample:.3f},{3.0 + 0.1 * sample:.3f}," + ",".join(values)
        )
    return "\n".join(lines) + "\n"


def generate_metrohm_vision(path: Path | str) -> None:
    """Write a deterministic Vision Air fixture."""
    Path(path).write_text(build_metrohm_vision(), encoding="utf-8", newline="\n")
