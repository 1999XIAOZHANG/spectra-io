"""Deterministic Raman Open Database (ROD) fixture generator.

The generated file mirrors the ROD layout: a CIF 2.0 header comment, one
``data_`` block, quoted and semicolon text values, an auxiliary loop, and the
``_raman_spectrum`` loop with the shift and intensity columns.
"""

from __future__ import annotations

import math
from pathlib import Path

#: Peak positions (cm-1) used by the synthetic spectrum.
PEAKS = ((300.0, 40.0, 900.0), (620.0, 55.0, 1400.0), (1350.0, 90.0, 700.0))

#: Baseline level of the synthetic spectrum.
BASELINE = 120.0


def spectrum_rows(*, n_points: int = 64, step: float = 27.0) -> list[tuple[float, float]]:
    """A deterministic Raman shift/intensity table."""
    rows: list[tuple[float, float]] = []
    for index in range(n_points):
        shift = 100.0 + step * index
        intensity = BASELINE
        for centre, width, height in PEAKS:
            intensity += height * math.exp(-(((shift - centre) / width) ** 2))
        rows.append((round(shift, 1), round(intensity, 1)))
    return rows


def build_rod(*, n_points: int = 64, reverse: bool = False) -> str:
    """Build one deterministic ROD CIF document."""
    rows = spectrum_rows(n_points=n_points)
    if reverse:
        rows = rows[::-1]

    lines = [
        "#\\#CIF_2.0",
        "#------------------------------------------------------------------------------",
        "#$Date: 2026-12-18 09:00:00 +0200 (Fri, 18 Dec 2026) $",
        "#$Revision: 1 $",
        "#------------------------------------------------------------------------------",
        "#",
        "# This file is available in the Raman Open Database (ROD),",
        "# http://solsa.crystallography.net/rod/",
        "#",
        "# Synthetic test fixture, not a real measurement.",
        "#",
        "data_9000001",
        "loop_",
        "_publ_author_name",
        "'Doe, J.'",
        "'Roe, R.'",
        "_publ_section_title",
        ";",
        " Synthetic Raman spectrum for the spectra-io fixture set",
        ";",
        "_journal_year                    2026",
        "_chemical_name_mineral           Diamond",
        "_chemical_formula_structural     'C'",
        "_chemical_formula_sum            'C'",
        "_chemical_name_systematic        'carbon'",
        "_raman_determination_method      experimental",
        "_raman_measurement_device.company 'HORIBA Jobin Yvon'",
        "_raman_measurement_device.model  T64000",
        "_raman_measurement_device.excitation_laser_wavelength 532",
        "_raman_measurement_device.diffraction_grating 600",
        "_raman_measurement_device.resolution 2",
        "_raman_measurement.environment   air",
        "_raman_measurement.temperature   300",
        "_raman_measurement.pressure      100",
        "_raman_measurement.background_subtraction no",
        "_raman_measurement.baseline_correction yes",
        "_raman_measurement.range_min     100.0",
        "_raman_measurement.range_max     1800.0",
        "_raman_measurement.integration_time 10",
        "_rod_database.code               9000001",
        "loop_",
        "_space_group_symop_id",
        "_space_group_symop_operation_xyz",
        "1 x,y,z",
        "2 -x,-y,-z",
        "3 x,-y,-z",
        "loop_",
        "_raman_spectrum.raman_shift",
        "_raman_spectrum.intensity",
    ]
    lines.extend(f"{shift} {intensity}" for shift, intensity in rows)
    return "\n".join(lines) + "\n"


def generate_raman_open_database(path: Path | str) -> None:
    """Write a deterministic ROD fixture."""
    Path(path).write_text(build_rod(), encoding="utf-8", newline="\n")
