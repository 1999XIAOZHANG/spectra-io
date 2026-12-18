"""Deterministic Horiba LabSpec text fixture generator."""

from __future__ import annotations

import math
from pathlib import Path


def build_labspec(*, n_points: int = 32) -> str:
    """Build a two column LabSpec text export."""
    lines = [
        "#Instrument=\tLabRAM",
        "#Acq. Time=2024/03/17 10:20:30",
        "#AxisType[0]=Wavelength",
        "#AxisUnit[0]=cm-1",
        "#AxisType[1]=Intensity",
        "#AxisUnit[1]=counts",
    ]
    for index in range(n_points):
        x = 200.0 + 2.0 * index
        value = math.exp(-(((x - 320.0) / 40.0) ** 2))
        lines.append(f"{x:.4f} {value:.8f}")
    return "\n".join(lines) + "\n"


def build_labspec_series(*, n_points: int = 16, n_spectra: int = 3) -> str:
    """Build a LabSpec export where every row is one spectrum."""
    lines = [
        "#Instrument=\tLabRAM",
        "#Acq. Time=2024/03/17 10:20:30",
        "#AxisType[1]=Raman Shift",
        "#AxisUnit[1]=cm-1",
        "\t" + "\t".join(f"{100.0 + index:.4f}" for index in range(n_points)),
    ]
    for spectrum in range(n_spectra):
        cells = [f"{float(spectrum):.4f}"]
        for index in range(n_points):
            x = 100.0 + index
            cells.append(f"{math.exp(-(((x - 110.0) / 8.0) ** 2)) * (1.0 + 0.1 * spectrum):.8f}")
        lines.append("\t" + "\t".join(cells))
    return "\n".join(lines) + "\n"


def generate_horiba_labspec(path: Path | str) -> None:
    """Write a deterministic LabSpec text fixture."""
    Path(path).write_text(build_labspec(), encoding="utf-8", newline="\n")
