"""Deterministic XRD ASCII fixture generator.

The four builders cover the suffixes this plugin claims: a headered ``.xy``
table, a headerless ``.xy`` table, a three-column ``.xye`` table with an
estimated standard deviation, a Rigaku ``.ras`` file with two data blocks, and
a Bruker DIFFRAC ``.uxd`` file with ``_`` header records.
"""

from __future__ import annotations

import math
from pathlib import Path

#: Peak positions, widths and heights of the synthetic diffraction pattern.
PEAKS = (
    (21.4, 0.35, 900.0),
    (27.2, 0.28, 420.0),
    (35.0, 0.40, 260.0),
    (52.5, 0.30, 120.0),
)

#: Default scan range, in degrees 2theta.
START = 5.0
STOP = 70.0
STEP = 0.1


def angles(*, start: float = START, stop: float = STOP, step: float = STEP) -> list[float]:
    """The 2theta sampling grid."""
    count = int(round((stop - start) / step)) + 1
    return [round(start + step * index, 3) for index in range(count)]


def counts(axis: list[float], *, scale: float = 1.0) -> list[float]:
    """A smooth background plus Gaussian peaks, as integer counts."""
    values: list[float] = []
    for value in axis:
        total = 40.0 + 0.15 * value
        for centre, width, height in PEAKS:
            total += height * math.exp(-0.5 * ((value - centre) / width) ** 2)
        values.append(round(scale * total, 1))
    return values


def build_xy(*, n_points: int = 0, scale: float = 1.0, header: bool = True) -> str:
    """One headered (or headerless) two-column ``.xy`` pattern."""
    axis = angles()
    if n_points:
        axis = axis[:n_points]
    values = counts(axis, scale=scale)
    lines: list[str] = []
    if header:
        lines += [
            "# Synthetic XRD pattern (2theta scan)",
            "# 2Theta (deg), Intensity (counts)",
        ]
    lines += [f"{angle:.3f},{value:.1f}" for angle, value in zip(axis, values, strict=True)]
    return "\n".join(lines) + "\n"


def build_xye(*, scale: float = 1.0) -> str:
    """A three-column ``.xye`` pattern: angle, counts and esd."""
    axis = angles()
    values = counts(axis, scale=scale)
    lines = ["2Theta(deg) counts esd"]
    for angle, value in zip(axis, values, strict=True):
        esd = round(math.sqrt(max(value, 1.0)), 2)
        lines.append(f"{angle:.3f} {value:.1f} {esd:.2f}")
    return "\n".join(lines) + "\n"


def build_ras(*, blocks: int = 2) -> str:
    """A Rigaku ``.ras`` file with one data block per scan."""
    axis = angles()
    lines = [
        "*RAS_HEADER_START*",
        '*COMMENT* "Synthetic XRD pattern"',
        '*MEAS_SCAN_AXIS_X* "2Theta/Theta"',
        '*MEAS_SCAN_START* "5.000"',
        '*MEAS_SCAN_STOP* "70.000"',
        '*MEAS_SCAN_STEP* "0.100"',
        "*RAS_HEADER_END*",
    ]
    for index in range(blocks):
        lines.append("*RAS_DATA_START*")
        for angle, value in zip(axis, counts(axis, scale=1.0 + 0.2 * index), strict=True):
            lines.append(f"{angle:.3f},{value:.1f}")
        lines.append("*RAS_DATA_END*")
    return "\n".join(lines) + "\n"


def build_uxd(*, sample_id: str = "SYNTHETIC-XRD") -> str:
    """A Bruker DIFFRAC ``.uxd`` file with ``_`` header records."""
    axis = angles()
    values = counts(axis)
    lines = [
        "[FileHeader]",
        "_FileHeader, 1",
        f'_SampleID, "{sample_id}"',
        "_ScanType, Locked Coupled",
        "_2Theta, 5.000, 70.000, 0.100",
        "_Counts, 651",
    ]
    lines += [f"{angle:.3f},{value:.1f}" for angle, value in zip(axis, values, strict=True)]
    return "\n".join(lines) + "\n"


def generate_xrd_ascii(path: Path | str) -> None:
    """Write a deterministic headered ``.xy`` fixture."""
    Path(path).write_text(build_xy(), encoding="utf-8", newline="\n")
