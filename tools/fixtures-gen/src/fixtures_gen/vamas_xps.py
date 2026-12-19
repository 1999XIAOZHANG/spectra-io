"""Deterministic VAMAS / ISO 14976 fixture generator.

Three builders cover the branches of the state machine: a REGULAR file with a
survey and a narrow region, an IRREGULAR file whose abscissa is stored with the
ordinates, and a file whose second block relies on the header inclusion list
and repeats only two of the forty block slots.
"""

from __future__ import annotations

import math
from pathlib import Path

#: First line of every generated file.
MARKER = "VAMAS Surface Chemical Analysis Standard Data Transfer Format 1988 May 4"

#: Photoemission peaks, in binding energy (eV).
PEAKS = (
    (284.8, 0.9, 2400.0),
    (532.4, 1.1, 900.0),
    (710.2, 1.4, 380.0),
)


def counts(binding_energy: float, *, scale: float = 1.0) -> float:
    background = 120.0 + 0.4 * max(binding_energy, 0.0)
    total = background
    for centre, width, height in PEAKS:
        total += height * math.exp(-0.5 * ((binding_energy - centre) / width) ** 2)
    return round(scale * total, 1)


def _header(
    scan_mode: str,
    blocks: int,
    *,
    inclusion: tuple[int, ...] = (),
    exp_mode: str = "NOEXP",
    regions: int = 0,
) -> list[str]:
    lines = [
        MARKER,
        "spectra-io synthetic fixture",
        "spectra-io",
        "spectra-io contributors",
        "XPS-SYNTHETIC-001",
        "1",
        "Synthetic survey and narrow scans",
        exp_mode,
        scan_mode,
    ]
    if exp_mode in ("MAP", "MAPDP", "NORM", "SDP"):
        lines.append(str(regions))
    lines += [
        "0",
        str(len(inclusion) if inclusion else 0),
    ]
    lines += [str(slot) for slot in inclusion]
    lines += [
        "0",
        "0",
        "0",
        str(blocks),
    ]
    return lines


def _block_prefix(
    block_id: str,
    sample_id: str,
    *,
    technique: str = "XPS",
    analyser_mode: str = "FAT",
    pass_energy: float = 100.0,
) -> list[str]:
    """The block records before the abscissa definition."""
    return [
        block_id,
        sample_id,
        "2026",
        "12",
        "19",
        "10",
        "0",
        "0",
        "0",
        "1",
        "synthetic spectrum",
        technique,
        "Al Ka",
        "150.0",
        "10.0",
        "0.5",
        "0.5",
        "0.0",
        "0.0",
        analyser_mode,
        f"{pass_energy:.1f}",
        "1.0",
        "4.5",
        "0.0",
        "0.5",
        "0.5",
        "0.0",
        "0.0",
    ]


def _block_suffix(*, dwell: float, scans: int) -> list[str]:
    """The block records after the corresponding-variable list."""
    return [
        "pulse counting",
        f"{dwell:.1f}",
        str(scans),
        "1.0",
        "0.0",
        "0.0",
        "0.0",
        "0",
    ]


def _regular_block(
    block_id: str,
    *,
    start: float = 1200.0,
    step: float = -1.0,
    n_points: int = 1201,
    species: str = "",
    transition: str = "",
    pass_energy: float = 100.0,
    dwell: float = 100.0,
    scans: int = 5,
    variables: tuple[str, ...] = ("Intensity",),
) -> list[str]:
    axis = [round(start + step * index, 4) for index in range(n_points)]
    columns = [
        [counts(energy, scale=1.0 + 0.1 * index) for energy in axis]
        for index in range(len(variables))
    ]
    lines = _block_prefix(block_id, "SAMPLE-1", pass_energy=pass_energy)
    lines += [
        species,
        transition,
        "0",
        "binding energy",
        "eV",
        f"{start:.4f}",
        f"{step:.4f}",
        str(len(variables)),
    ]
    for name in variables:
        lines += [name, "counts"]
    lines += _block_suffix(dwell=dwell, scans=scans)
    lines += [str(n_points * len(variables))]
    for column in columns:
        minimum = min(column) if column else 0.0
        maximum = max(column) if column else 0.0
        lines += [f"{minimum:.1f}", f"{maximum:.1f}"]
    for point in range(n_points):
        for column in columns:
            lines.append(f"{column[point]:.1f}")
    return lines


def build_vamas(*, blocks: int = 2) -> str:
    """A REGULAR file: one survey region plus one narrow C 1s region."""
    lines = _header("REGULAR", blocks)
    lines += _regular_block(
        "survey", start=1200.0, step=-1.0, n_points=1201, pass_energy=100.0, scans=3
    )
    if blocks > 1:
        lines += _regular_block(
            "narrow",
            start=290.0,
            step=0.05,
            n_points=201,
            species="C",
            transition="1s",
            pass_energy=20.0,
            dwell=200.0,
            scans=10,
        )
    return "\n".join(lines) + "\n"


def build_vamas_irregular() -> str:
    """An IRREGULAR file where the abscissa is stored with the ordinates."""
    # A non-uniform grid, descending like a typical binding-energy axis.
    axis = [round(1200.0 - 0.5 * index - 0.02 * index**2, 4) for index in range(121)]
    values = [counts(energy, scale=1.2) for energy in axis]
    lines = _header("IRREGULAR", 1)
    lines += _block_prefix("irregular", "SAMPLE-2", pass_energy=50.0)
    lines += [
        "O",
        "1s",
        "0",
        "2",
        "binding energy",
        "eV",
        "Intensity",
        "counts",
    ]
    lines += _block_suffix(dwell=150.0, scans=4)
    lines += [
        str(len(axis) * 2),
        f"{min(axis):.4f}",
        f"{max(axis):.4f}",
        f"{min(values):.1f}",
        f"{max(values):.1f}",
    ]
    for energy, value in zip(axis, values, strict=True):
        lines += [f"{energy:.4f}", f"{value:.1f}"]
    return "\n".join(lines) + "\n"


def build_vamas_inclusion() -> str:
    """Two blocks where the second repeats only the technique and pass energy.

    The inclusion list is 1-based, so the technique (slot 8 in the reader's
    0-based numbering) is listed as record 9 and the pass energy as 22.
    """
    lines = _header("REGULAR", 2, inclusion=(9, 22))
    lines += _regular_block("survey", n_points=201, pass_energy=100.0)
    lines += [
        "narrow",
        "SAMPLE-1",
        "XPS",
        "20.0",
    ]
    # The data section is never part of the inclusion list: every block always
    # carries its ordinal count, the per-variable limits and the values.
    values = [counts(1200.0 - index) for index in range(201)]
    lines += ["201", f"{min(values):.1f}", f"{max(values):.1f}"]
    lines += [f"{value:.1f}" for value in values]
    return "\n".join(lines) + "\n"


def build_vamas_regions(*, regions: int = 3) -> str:
    """A REGULAR file with ``regions`` narrow scans and a declared region count."""
    definitions = (
        ("survey", 1200.0, -1.0, 201, "", "", 100.0),
        ("narrow-c", 290.0, 0.05, 101, "C", "1s", 20.0),
        ("narrow-o", 540.0, 0.05, 101, "O", "1s", 20.0),
    )
    chosen = definitions[:regions]
    lines = _header("REGULAR", len(chosen), exp_mode="NORM", regions=len(chosen))
    for block_id, start, step, n_points, species, transition, pass_energy in chosen:
        lines += _regular_block(
            block_id,
            start=start,
            step=step,
            n_points=n_points,
            species=species,
            transition=transition,
            pass_energy=pass_energy,
        )
    return "\n".join(lines) + "\n"


def build_vamas_multivariable() -> str:
    """One REGULAR block with two corresponding variables."""
    lines = _header("REGULAR", 1)
    lines += _regular_block(
        "multi",
        start=100.0,
        step=0.5,
        n_points=11,
        species="C",
        transition="1s",
        variables=("Intensity", "Background"),
    )
    return "\n".join(lines) + "\n"


def build_vamas_irregular_multivariable() -> str:
    """An IRREGULAR block with the abscissa plus two variables."""
    axis = [round(1200.0 - 0.5 * index - 0.02 * index**2, 4) for index in range(121)]
    first = [counts(energy) for energy in axis]
    second = [counts(energy, scale=0.5) for energy in axis]
    lines = _header("IRREGULAR", 1)
    lines += _block_prefix("irregular-multi", "SAMPLE-2", pass_energy=50.0)
    lines += [
        "O",
        "1s",
        "0",
        "3",
        "binding energy",
        "eV",
        "Intensity",
        "counts",
        "Background",
        "counts",
    ]
    lines += _block_suffix(dwell=150.0, scans=4)
    lines += [str(len(axis) * 3), f"{min(axis):.4f}", f"{max(axis):.4f}"]
    for column in (first, second):
        lines += [f"{min(column):.1f}", f"{max(column):.1f}"]
    for energy, one, two in zip(axis, first, second, strict=True):
        lines += [f"{energy:.4f}", f"{one:.1f}", f"{two:.1f}"]
    return "\n".join(lines) + "\n"


def build_vamas_zero_ordinates() -> str:
    """A block whose ordinate count is zero."""
    lines = _header("REGULAR", 1)
    lines += _regular_block("empty", n_points=0)
    return "\n".join(lines) + "\n"


def build_vamas_non_finite() -> str:
    """A block whose last ordinate is ``nan``."""
    lines = build_vamas(blocks=1).splitlines()
    lines[-1] = "nan"
    return "\n".join(lines) + "\n"


def build_vamas_non_monotonic() -> str:
    """An IRREGULAR block whose first two abscissa values are equal."""
    lines = build_vamas_irregular().splitlines()
    data_start = len(lines) - 2 * 121
    lines[data_start] = lines[data_start + 2]
    return "\n".join(lines) + "\n"


def build_vamas_region_mismatch() -> str:
    """Two blocks behind a header that declares three regions."""
    lines = _header("REGULAR", 2, exp_mode="NORM", regions=3)
    lines += _regular_block("survey", start=1200.0, step=-1.0, n_points=101)
    lines += _regular_block(
        "narrow", start=290.0, step=0.05, n_points=101, species="C", transition="1s"
    )
    return "\n".join(lines) + "\n"


def build_vamas_additional_parameters() -> str:
    """A block carrying one additional parameter record."""
    axis = [round(1000.0 - 0.5 * index, 4) for index in range(21)]
    values = [counts(energy) for energy in axis]
    lines = _header("REGULAR", 1)
    lines += _block_prefix("parameters", "SAMPLE-3")
    lines += ["C", "1s", "0", "binding energy", "eV", "1000.0", "-0.5", "1"]
    lines += ["Intensity", "counts"]
    lines += [
        "pulse counting",
        "100.0",
        "5",
        "1.0",
        "0.0",
        "0.0",
        "0.0",
        "1",
        "operator note",
        "text",
        "calibrated",
    ]
    lines += [str(len(values)), f"{min(values):.1f}", f"{max(values):.1f}"]
    lines += [f"{value:.1f}" for value in values]
    return "\n".join(lines) + "\n"


def generate_vamas_xps(path: Path | str) -> None:
    """Write the REGULAR two-region fixture."""
    Path(path).write_text(build_vamas(), encoding="utf-8", newline="\n")
