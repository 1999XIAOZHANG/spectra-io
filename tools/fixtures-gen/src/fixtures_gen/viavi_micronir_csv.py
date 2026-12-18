"""Deterministic VIAVI MicroNIR CSV fixture generator."""

from __future__ import annotations

import math
from pathlib import Path


def build_viavi_micronir_csv(*, n_points: int = 24, n_samples: int = 6) -> str:
    """Build a MicroNIR CSV matrix export."""
    wavelengths = [1100.0 + 20.0 * index for index in range(n_points)]
    lines = [
        "MicroNIR Pro CSV export",
        "Instrument: MicroNIR 1700",
        "Serial: MNIR-001",
        "Sample," + ",".join(f"{value:.1f}" for value in wavelengths),
    ]
    for sample in range(n_samples):
        values = []
        for wavelength in wavelengths:
            peak = math.exp(-(((wavelength - 1450.0) / 90.0) ** 2))
            values.append(f"{0.1 + 0.7 * peak + 0.01 * sample:.8f}")
        lines.append(f"drug_{sample + 1:03d}," + ",".join(values))
    return "\n".join(lines) + "\n"


def generate_viavi_micronir_csv(path: Path | str) -> None:
    """Write a deterministic MicroNIR CSV fixture."""
    Path(path).write_text(build_viavi_micronir_csv(), encoding="utf-8", newline="\n")
