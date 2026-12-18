"""Deterministic Si-Ware NeoSpectra fixture generators."""

from __future__ import annotations

import math
from pathlib import Path


def _wavelengths(n_points: int) -> list[float]:
    return [1100.0 + 20.0 * index for index in range(n_points)]


def _value(wavelength: float, sample: int) -> float:
    peak = math.exp(-(((wavelength - 1450.0) / 100.0) ** 2))
    return 0.15 + 0.55 * peak + 0.02 * sample


def build_neospectra_wide(*, n_points: int = 24, n_samples: int = 5) -> str:
    """Build a wide Open Soil Spectral Library style matrix."""
    wavelengths = _wavelengths(n_points)
    lines = [
        "# Open Soil Spectral Library slice",
        "id.layer_uuid_txt,oc_usda.calc_wt," + ",".join(f"{value:.1f}" for value in wavelengths),
    ]
    for sample in range(n_samples):
        values = [f"{_value(wavelength, sample):.8f}" for wavelength in wavelengths]
        lines.append(f"uuid-{sample + 1:04d},{5.0 + 0.5 * sample:.3f}," + ",".join(values))
    return "\n".join(lines) + "\n"


def build_neospectra_axis(*, n_points: int = 16) -> str:
    """Build an axis-first NeoSpectra CSV export."""
    lines = [
        "# Si-Ware NeoSpectra export",
        "Axis: wavelength (nm)",
        "Wavelength_nm,absorbance",
    ]
    for index in range(n_points):
        wavelength = _wavelengths(n_points)[index]
        lines.append(f"{wavelength:.1f},{_value(wavelength, 0):.8f}")
    return "\n".join(lines) + "\n"


def generate_siware_neospectra(path: Path | str) -> None:
    """Write a deterministic NeoSpectra wide fixture."""
    Path(path).write_text(build_neospectra_wide(), encoding="utf-8", newline="\n")
