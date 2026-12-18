"""Deterministic ENVI spectral library fixture generator."""

from __future__ import annotations

import math
import struct
from pathlib import Path


def build_sli(*, n_points: int = 32, n_spectra: int = 3) -> bytes:
    """Build the binary payload of an ENVI spectral library."""
    payload = bytearray()
    for spectrum in range(n_spectra):
        for index in range(n_points):
            x = 400.0 + 10.0 * index
            value = math.exp(-(((x - 470.0) / 40.0) ** 2)) * (1.0 + 0.05 * spectrum)
            payload += struct.pack("<f", value)
    return bytes(payload)


def build_hdr(*, n_points: int = 32, n_spectra: int = 3) -> str:
    """Build the ENVI header of a spectral library."""
    wavelengths = ", ".join(f"{400.0 + 10.0 * index:.1f}" for index in range(n_points))
    names = ", ".join(f"sample_{index}" for index in range(n_spectra))
    lines = [
        "ENVI",
        f"samples = {n_points}",
        f"lines = {n_spectra}",
        "bands = 1",
        "header offset = 0",
        "file type = ENVI Spectral Library",
        "data type = 4",
        "interleave = bsq",
        "byte order = 0",
        "wavelength units = nm",
        f"wavelength = {{{wavelengths}}}",
        f"spectra names = {{{names}}}",
    ]
    return "\n".join(lines) + "\n"


def generate_envi_sli(path: Path | str) -> None:
    """Write a deterministic ENVI spectral library (payload plus header)."""
    path = Path(path)
    path.write_bytes(build_sli())
    path.with_suffix(".hdr").write_text(build_hdr(), encoding="utf-8", newline="\n")
