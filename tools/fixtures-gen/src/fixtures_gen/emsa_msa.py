"""Deterministic EMSA/MAS MSA fixture generator."""

from __future__ import annotations

import math
from pathlib import Path


def build_msa(*, n_points: int = 32) -> str:
    """Build a small ISO 22029 style file."""
    lines = [
        "#FORMAT: 1 1",
        "#TITLE: synthetic EDS spectrum",
        f"#NPOINTS: {n_points}",
        "#XUNITS: eV",
        "#YUNITS: counts",
        "#DATATYPE: XY",
        "#YLABEL: intensity",
        "#SPECTRUM",
    ]
    for index in range(n_points):
        x = 0.05 + 0.02 * index
        value = math.exp(-(((x - 0.35) / 0.08) ** 2))
        lines.append(f"{x:.6f}, {value:.6f}")
    lines.append("#ENDOFDATA")
    return "\n".join(lines) + "\n"


def generate_emsa_msa(path: Path | str) -> None:
    """Write a deterministic .msa fixture."""
    Path(path).write_text(build_msa(), encoding="utf-8", newline="\n")
