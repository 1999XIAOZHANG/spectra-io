"""Deterministic PP Systems UniSpec fixture generator."""

from __future__ import annotations

import math
from pathlib import Path


def _row(wavelength: float, index: int) -> tuple[float, float, float]:
    peak = math.exp(-(((wavelength - 550.0) / 40.0) ** 2))
    white = 8000.0 + 10.0 * index
    target = white * (0.3 + 0.5 * peak)
    reflectance = target / white * 100.0
    return white, target, reflectance


def build_unispec(
    *, variant: str = "sc", points: int = 8, start: float = 400.0, step: float = 10.0
) -> str:
    """Build a deterministic UniSpec export as text."""
    if variant not in ("sc", "dc"):
        raise ValueError(f"unsupported UniSpec variant {variant!r}")
    suffix = ".SPT" if variant == "sc" else ".SPU"
    lines = [
        f"File: synthetic{suffix}",
        "Date: 2026-01-01",
        "Notes: synthetic PP Systems fixture",
    ]
    if variant == "sc":
        lines.append("Wavelength (nm)\tDN White\tDN Target\tReflectance")
    else:
        lines.append("Wavelength (nm)\tChannel A DN\tChannel B DN\tReflectance")
    for index in range(points):
        wavelength = start + step * index
        white, target, reflectance = _row(wavelength, index)
        if variant == "sc":
            cells = (wavelength, white, target, reflectance)
        else:
            cells = (wavelength, white, white * 0.5, reflectance)
        lines.append("\t".join(f"{value:.6f}" for value in cells))
    return "\n".join(lines) + "\n"


def generate_pp_systems_unispec(path: Path | str) -> None:
    """Write a deterministic UniSpec SC fixture."""
    Path(path).write_text(build_unispec(), encoding="utf-8")
