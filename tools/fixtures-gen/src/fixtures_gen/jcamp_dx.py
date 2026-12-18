"""Deterministic JCAMP-DX fixture generator."""

from __future__ import annotations

import math
from pathlib import Path

POINTS = 256
START = 400.0
STEP = 4.0


def values() -> tuple[list[float], list[float]]:
    """A fixed two-peak spectrum; no randomness, no timestamps."""
    xs: list[float] = []
    ys: list[float] = []
    for index in range(POINTS):
        x = round(START + STEP * index, 6)
        peak_a = math.exp(-(((x - 1000.0) / 50.0) ** 2))
        peak_b = 0.5 * math.exp(-(((x - 1600.0) / 80.0) ** 2))
        xs.append(x)
        ys.append(round(peak_a + peak_b, 10))
    return xs, ys


def generate_jcamp_dx(path: Path | str) -> None:
    """Write a deterministic .jdx fixture."""
    xs, ys = values()
    lines = [
        "##TITLE=synthetic jcamp-dx fixture",
        "##DATATYPE=INFRARED SPECTRUM",
        "##JCAMPDX=4.24",
        "##XUNITS=cm-1",
        "##YUNITS=counts",
        "##XYDATA=XY",
        f"##XYPOINTS=(1-{POINTS})",
    ]
    for x, y in zip(xs, ys, strict=True):
        lines.append(f"{repr(x)} {repr(y)}")
    lines.append("##END")
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
