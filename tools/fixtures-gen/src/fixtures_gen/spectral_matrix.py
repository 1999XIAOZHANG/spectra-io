"""Deterministic wide spectral matrix fixture generator."""

from __future__ import annotations

import math
from pathlib import Path


def build_spectral_matrix(*, n_points: int = 24, n_samples: int = 5) -> str:
    """Build a generic one-spectrum-per-row matrix."""
    wavelengths = [1100.0 + 40.0 * index for index in range(n_points)]
    lines = [
        "# synthetic wide spectral matrix",
        "Title: bench instrument export",
        "Operator: spectra-io",
        "sample_id,protein,moisture," + ",".join(f"{value:.1f}" for value in wavelengths),
    ]
    for sample in range(n_samples):
        values = []
        for wavelength in wavelengths:
            peak = math.exp(-(((wavelength - 1450.0) / 120.0) ** 2))
            values.append(f"{0.15 + 0.5 * peak + 0.01 * sample:.8f}")
        lines.append(
            f"sample_{sample + 1:03d},{12.0 + 0.5 * sample:.3f},"
            f"{8.0 + 0.2 * sample:.3f}," + ",".join(values)
        )
    return "\n".join(lines) + "\n"


def generate_spectral_matrix(path: Path | str) -> None:
    """Write a deterministic wide matrix fixture."""
    Path(path).write_text(build_spectral_matrix(), encoding="utf-8", newline="\n")
