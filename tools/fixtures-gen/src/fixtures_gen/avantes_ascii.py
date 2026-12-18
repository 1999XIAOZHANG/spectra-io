"""Deterministic Avantes AvaSoft ASCII fixture generator."""

from __future__ import annotations

import math
from pathlib import Path


def build_avantes(*, n_points: int = 32) -> str:
    """Build a small wave table export."""
    lines = [
        "Avantes AvaSoft export",
        "Spectrometer: AvaSpec 2048",
        "Wave;Intensity;Counts",
        "nm;arb;counts",
    ]
    for index in range(n_points):
        x = 400.0 + 5.0 * index
        value = math.exp(-(((x - 500.0) / 40.0) ** 2))
        lines.append(f"{x:.4f};{value:.8f};{value * 1000.0:.2f}")
    return "\n".join(lines) + "\n"


def build_avantes_irr(*, n_points: int = 16) -> str:
    """Build a small two column irradiance trace."""
    lines = []
    for index in range(n_points):
        x = 380.0 + 10.0 * index
        lines.append(f"{x:.4f} {math.exp(-(((x - 450.0) / 30.0) ** 2)):.8f}")
    return "\n".join(lines) + "\n"


def generate_avantes_ascii(path: Path | str) -> None:
    """Write a deterministic wave table fixture."""
    Path(path).write_text(build_avantes(), encoding="utf-8", newline="\n")
