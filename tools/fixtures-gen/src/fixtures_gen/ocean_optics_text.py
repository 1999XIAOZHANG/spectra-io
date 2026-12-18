"""Deterministic Ocean Optics ASCII fixture generators."""

from __future__ import annotations

import math
from pathlib import Path


def build_ocean_text(*, n_points: int = 32) -> str:
    """Build a SpectraSuite style two-column export."""
    lines = [
        "SpectraSuite Data File",
        "Date: 2026-01-01",
        "User: spectra-io",
        "Integration Time (usec): 100000",
        ">>>>>Begin Processed Spectral Data<<<<<",
    ]
    for index in range(n_points):
        wavelength = 400.0 + 10.0 * index
        value = 0.1 + 0.7 * math.exp(-(((wavelength - 600.0) / 80.0) ** 2))
        lines.append(f"{wavelength:.2f},{value:.8f}")
    lines.append(">>>>>End Processed Spectral Data<<<<<")
    return "\n".join(lines) + "\n"


def build_ocean_jaz(*, n_points: int = 24) -> str:
    """Build a Jaz W/D/R/S/P multichannel export."""
    lines = [
        "Jaz Data File",
        ">>>>>Begin Spectral Data<<<<<",
    ]
    for index in range(n_points):
        wavelength = 400.0 + 10.0 * index
        sample = 0.1 + 0.6 * math.exp(-(((wavelength - 550.0) / 70.0) ** 2))
        lines.append(f"{wavelength:.2f}\t0.001000\t1.000000\t{sample:.8f}\t{sample * 1.5:.8f}")
    lines.append(">>>>>End Spectral Data<<<<<")
    return "\n".join(lines) + "\n"


def build_ocean_transmission(*, n_points: int = 16) -> str:
    """Build a headerless two-column transmission trace."""
    lines = []
    for index in range(n_points):
        wavelength = 400.0 + 20.0 * index
        lines.append(f"{wavelength:.2f},{0.5 + 0.01 * index:.8f}")
    return "\n".join(lines) + "\n"


def generate_ocean_optics_text(path: Path | str) -> None:
    """Write a deterministic Ocean Optics fixture."""
    Path(path).write_text(build_ocean_text(), encoding="utf-8", newline="\n")
