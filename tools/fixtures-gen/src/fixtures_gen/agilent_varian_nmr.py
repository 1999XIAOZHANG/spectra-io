"""Deterministic Agilent/Varian ``fid`` + ``procpar`` fixture generator."""

from __future__ import annotations

import struct
from pathlib import Path

import numpy as np

STATUS_DATA = 0x0008
STATUS_32 = 0x0020
STATUS_FLOAT = 0x0080
STATUS_MOTOROLA = 0x0800


def build_procpar(*, sw: float = 10000.0, sfrq: float = 400.13, n_complex: int = 1024) -> bytes:
    """Build a ``procpar`` parameter file."""
    np_points = 2 * n_complex
    lines = [
        f"sw {sw} {sw} 0 0 0",
        f"np {np_points} {np_points} 0 0 0",
        f"sfrq {sfrq} {sfrq} 0 0 0",
        "tn H1 0 0 0 0 0",
        "dn H1 0 0 0 0 0",
        "tof 0 0 0 0 0 0",
        "nt 1 1 0 0 0",
        "d1 1 1 0 0 0",
        "seqfil zg zg 0 0 0",
        "solvent CDCl3 0 0 0 0 0",
        "temp 25 25 0 0 0",
    ]
    return ("\n".join(lines) + "\n").encode("ascii")


def build_varian_fid(
    *,
    n_complex: int = 1024,
    sw: float = 10000.0,
    float_data: bool = True,
    motorola: bool = True,
) -> bytes:
    """Build a 32-byte file header, one 28-byte block header and interleaved data."""
    np_points = 2 * n_complex
    ebytes = 4
    tbytes = np_points * ebytes
    nbheaders = 1
    bbytes = 28 * nbheaders + tbytes
    status = STATUS_DATA
    status |= STATUS_FLOAT if float_data else STATUS_32
    status |= STATUS_MOTOROLA if motorola else 0

    header = struct.pack(">6i", 1, 1, np_points, ebytes, tbytes, bbytes)
    header += struct.pack(">2h", 1, status)
    header += struct.pack(">i", nbheaders)
    block = struct.pack(">4hi4f", 1, status, 0, 0, n_complex, 0.0, 0.0, 0.0, 0.0)

    order = ">" if motorola else "<"
    dtype = np.dtype(f"{order}{'f4' if float_data else 'i4'}")
    time = np.arange(n_complex, dtype=np.float64) / sw
    decay = np.exp(-time / 0.05)
    real = 30000.0 * decay * np.cos(2.0 * np.pi * 2000.0 * time)
    imaginary = 30000.0 * decay * np.sin(2.0 * np.pi * 2000.0 * time)
    interleaved = np.empty(np_points, dtype=dtype)
    interleaved[0::2] = real
    interleaved[1::2] = imaginary
    return header + block + interleaved.tobytes()


def build_varian_dataset(
    root: Path | str,
    *,
    n_complex: int = 1024,
    sw: float = 10000.0,
    sfrq: float = 400.13,
    float_data: bool = True,
    motorola: bool = True,
) -> Path:
    """Create a ``.fid`` directory and return its path."""
    folder = Path(root)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "procpar").write_bytes(build_procpar(sw=sw, sfrq=sfrq, n_complex=n_complex))
    (folder / "fid").write_bytes(
        build_varian_fid(
            n_complex=n_complex,
            sw=sw,
            float_data=float_data,
            motorola=motorola,
        )
    )
    return folder


def generate_agilent_varian_nmr(path: Path | str) -> None:
    """Write a deterministic Varian ``.fid`` fixture directory."""
    build_varian_dataset(path)
