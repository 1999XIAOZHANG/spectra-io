"""Deterministic Bruker OPUS .dpt fixture generator."""

from __future__ import annotations

import math
from pathlib import Path


def build_dpt(*, n_points: int = 64) -> str:
    """Build a small two column .dpt export."""
    lines = ["# OPUS ASCII export", ""]
    for index in range(n_points):
        x = 400.0 + 30.0 * index
        value = math.exp(-(((x - 1650.0) / 250.0) ** 2))
        lines.append(f"{round(x, 4)},{round(value, 8)}")
    return "\n".join(lines) + "\n"


def generate_bruker_dpt(path: Path | str) -> None:
    """Write a deterministic .dpt fixture."""
    Path(path).write_text(build_dpt(), encoding="utf-8", newline="\n")
