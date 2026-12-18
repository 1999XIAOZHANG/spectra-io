"""Deterministic Spectral Evolution .sed fixture generator."""

from __future__ import annotations

import math
from pathlib import Path


def build_sed(*, n_points: int = 32) -> str:
    """Build a small .sed export."""
    lines = [
        "Version: 4.0",
        "Instrument: PSR-3500",
        "Measurement: Reflectance",
        "Channels: 2",
        "Wavelength Range: 350-2500",
        "",
        "Data:",
        "Wvl\tDN\tReflect. %",
    ]
    for index in range(n_points):
        x = 400.0 + 50.0 * index
        value = math.exp(-(((x - 1000.0) / 150.0) ** 2))
        lines.append(f"{round(x, 4)}\t{round(1000.0 * value, 6)}\t{round(100.0 * value, 6)}")
    return "\n".join(lines) + "\n"


def generate_spectral_evolution_sed(path: Path | str) -> None:
    """Write a deterministic .sed fixture."""
    Path(path).write_text(build_sed(), encoding="utf-8", newline="\n")
