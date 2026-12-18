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


def _header(scan_mode: str, blocks: int, *, inclusion: tuple[int, ...] = ()) -> list[str]:
    lines = [
        MARKER,
        "spectra-io synthetic fixture",
        "spectra-io",
        "spectra-io contributors",
        "XPS-SYNTHETIC-001",
        "1",
        "Synthetic survey and narrow scans",
        "NOEXP",
        scan_mode,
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
) -> list[str]:
    axis = [round(start + step * index, 4) for index in range(n_points)]
    values = [counts(energy) for energy in axis]
    lines = _block_prefix(block_id, "SAMPLE-1", pass_energy=pass_energy)
    lines += [
        species,
        transition,
        "0",
        "binding energy",
        "eV",
        f"{start:.4f}",
        f"{step:.4f}",
        "1",
        "Intensity",
        "counts",
    ]
    lines += _block_suffix(dwell=dwell, scans=scans)
    lines += [str(n_points), f"{min(values):.1f}", f"{max(values):.1f}"]
    lines += [f"{value:.1f}" for value in values]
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


def generate_vamas_xps(path: Path | str) -> None:
    """Write the REGULAR two-region fixture."""
    Path(path).write_text(build_vamas(), encoding="utf-8", newline="\n")
