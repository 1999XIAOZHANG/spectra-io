"""Deterministic FOSS WinISI / ISIscan text fixture generators."""

from __future__ import annotations

import math
from pathlib import Path


def _wavelengths(n_points: int) -> list[float]:
    return [1100.0 + 4.0 * index for index in range(n_points)]


def _value(wavelength: float, sample: int) -> float:
    peak = math.exp(-(((wavelength - 1450.0) / 180.0) ** 2))
    return 0.12 + 0.6 * peak + 0.01 * sample


def build_foss_winisi_text(*, n_points: int = 32, n_samples: int = 8) -> str:
    """Build a ``Wavelengths:`` block export."""
    wavelengths = _wavelengths(n_points)
    lines = [
        "Spectra and Constituent Data File",
        "ISIscan export",
        "Instrument: NIRSystems 6500",
        "Wavelengths:",
        ",".join(f"{value:.1f}" for value in wavelengths),
        ",".join(f"p{index}" for index in range(n_points)),
    ]
    for sample in range(n_samples):
        values = [f"{_value(wavelength, sample):.8f}" for wavelength in wavelengths]
        lines.append(f"sample_{sample + 1:03d}," + ",".join(values))
    return "\n".join(lines) + "\n"


def build_foss_winisi_csv(*, n_points: int = 24, n_samples: int = 6) -> str:
    """Build the wide CSV export with constituent columns."""
    wavelengths = _wavelengths(n_points)
    lines = [
        'ISIscan export,"Spectra and Constituent Data File"',
        "ID,protein,moisture," + ",".join(f"{value:.1f}" for value in wavelengths),
    ]
    for sample in range(n_samples):
        values = [f"{_value(wavelength, sample):.8f}" for wavelength in wavelengths]
        lines.append(
            f"scan_{sample + 1:03d},{12.0 + 0.4 * sample:.3f},"
            f"{9.0 + 0.3 * sample:.3f}," + ",".join(values)
        )
    return "\n".join(lines) + "\n"


def generate_foss_winisi_text(path: Path | str) -> None:
    """Write a deterministic FOSS text fixture."""
    Path(path).write_text(build_foss_winisi_text(), encoding="utf-8", newline="\n")
