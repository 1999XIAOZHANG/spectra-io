"""Deterministic Bruker TopSpin ``.d`` fixture generator."""

from __future__ import annotations

from pathlib import Path

import numpy as np


def build_acqus(
    *,
    n_complex: int = 1024,
    sw_h: float = 10000.0,
    sfo1: float = 400.13,
) -> bytes:
    """Build an ``acqus`` parameter file."""
    lines = [
        "##TITLE= synthetic TopSpin dataset",
        "##JCAMPDX= 5.0",
        "##DATATYPE= NMR FID",
        "##$TD= " + str(2 * n_complex),
        f"##$SW_h= {sw_h}",
        f"##$SW= {sw_h / sfo1:.6f}",
        f"##$SFO1= {sfo1}",
        f"##$BF1= {sfo1}",
        "##$O1= 0.0",
        "##$BYTORDA= 0",
        "##$AQ_mod= 3",
        "##$NUC1= <1H>",
        "##$PULPROG= <zg30>",
        "##$SOLVENT= <CDCl3>",
        "##$DATE= 2024-01-02",
        "##$TIME= 03:04:05",
        "##END=",
    ]
    return ("\n".join(lines) + "\n").encode("ascii")


def build_fid(
    *,
    n_complex: int = 1024,
    sw_h: float = 10000.0,
    frequency: float = 2000.0,
) -> bytes:
    """Build an interleaved int32 little-endian FID."""
    time = np.arange(n_complex, dtype=np.float64) / sw_h
    decay = np.exp(-time / 0.05)
    real = 30000.0 * decay * np.cos(2.0 * np.pi * frequency * time)
    imaginary = 30000.0 * decay * np.sin(2.0 * np.pi * frequency * time)
    interleaved = np.empty(2 * n_complex, dtype="<i4")
    interleaved[0::2] = np.rint(real).astype(np.int32)
    interleaved[1::2] = np.rint(imaginary).astype(np.int32)
    return interleaved.tobytes()


def build_procs(
    *,
    si: int = 2048,
    sw_p: float = 10000.0,
    sf: float = 400.13,
    offset: float = 10.0,
) -> bytes:
    """Build a ``procs`` parameter file."""
    lines = [
        "##TITLE= synthetic processing",
        f"##$SI= {si}",
        f"##$SW_p= {sw_p}",
        f"##$SF= {sf}",
        "##$SFO1= " + str(sf),
        f"##$OFFSET= {offset}",
        "##$BYTORDP= 0",
        "##$NC_proc= 0",
        "##$AXN= <1H>",
        "##$WDW= <no>",
        "##$LB= 0.3",
        "##$PHC0= 0.0",
        "##$PHC1= 0.0",
        "##END=",
    ]
    return ("\n".join(lines) + "\n").encode("ascii")


def build_processed_spectrum(
    *,
    si: int = 2048,
    sw_p: float = 10000.0,
    sf: float = 400.13,
    offset: float = 10.0,
    centre: float = 7.2,
) -> bytes:
    """Build a ``1r`` int32 little-endian spectrum with one Lorentzian peak."""
    step = sw_p / (si * sf)
    ppm = offset - np.arange(si, dtype=np.float64) * step
    gamma = 0.05
    values = 1.0e6 * gamma**2 / ((ppm - centre) ** 2 + gamma**2)
    return np.rint(values).astype("<i4").tobytes()


def build_topspin_dataset(
    root: Path | str,
    *,
    n_complex: int = 1024,
    sw_h: float = 10000.0,
    sfo1: float = 400.13,
    si: int = 2048,
    offset: float = 10.0,
    with_processed: bool = True,
) -> Path:
    """Create a complete TopSpin ``.d`` directory and return its path."""
    folder = Path(root)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "acqus").write_bytes(build_acqus(n_complex=n_complex, sw_h=sw_h, sfo1=sfo1))
    (folder / "fid").write_bytes(build_fid(n_complex=n_complex, sw_h=sw_h))

    if with_processed:
        processed = folder / "pdata" / "1"
        processed.mkdir(parents=True, exist_ok=True)
        (processed / "procs").write_bytes(build_procs(si=si, sw_p=sw_h, sf=sfo1, offset=offset))
        (processed / "1r").write_bytes(
            build_processed_spectrum(si=si, sw_p=sw_h, sf=sfo1, offset=offset)
        )
    return folder


def generate_bruker_topspin(path: Path | str) -> None:
    """Write a deterministic TopSpin ``.d`` fixture directory."""
    build_topspin_dataset(path)
