"""Deterministic Spectra Vista / GER SIG fixture generator."""

from __future__ import annotations

import math
from pathlib import Path


def build_svc_ger_sig(*, n_points: int = 32) -> str:
    """Build a four-column SIG export."""
    lines = [
        "Spectra Vista SIG Data",
        "instrument=HR-1024i",
        "HI: 1234 (HR-1024i)",
        "optic=LENS 4(1)",
        "units=Radiance",
        "integration=10",
        "scan coadds=10",
        "battery=7.8",
        "factors=[1.0000, 1.0000, 1.0000]",
        "latitude=36.0",
        "longitude=-119.0",
        "data=",
    ]
    for index in range(n_points):
        wavelength = 350.0 + 20.0 * index
        reflectance = 0.25 + 0.5 * math.exp(-(((wavelength - 850.0) / 260.0) ** 2))
        reference = 1.2 + 0.01 * index
        target = reference * reflectance
        lines.append(f"{wavelength:.3f}\t{reference:.8f}\t{target:.8f}\t{reflectance:.8f}")
    return "\n".join(lines) + "\n"


def generate_svc_ger_sig(path: Path | str) -> None:
    """Write a deterministic SIG fixture."""
    Path(path).write_text(build_svc_ger_sig(), encoding="utf-8", newline="\n")
