"""Deterministic USGS AREF fixture generator."""

from __future__ import annotations

import math
from pathlib import Path


def build_aref(*, n_points: int = 32) -> str:
    """Build a small AREF dump."""
    lines = ["Record=1 AREF synthetic reflectance"]
    for index in range(n_points):
        value = 0.1 + 0.5 * math.exp(-(((index - 12.0) / 6.0) ** 2))
        lines.append(f"{value:.8f}")
    return "\n".join(lines) + "\n"


def generate_usgs_aref(path: Path | str) -> None:
    """Write a deterministic AREF fixture."""
    Path(path).write_text(build_aref(), encoding="utf-8", newline="\n")
