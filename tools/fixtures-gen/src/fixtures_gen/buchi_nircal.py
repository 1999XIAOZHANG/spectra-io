"""Deterministic BUCHI NIRCal fixture generator."""

from __future__ import annotations

import math
import struct
from pathlib import Path


def _spectrum(index: int, points: int) -> list[float]:
    values = []
    for point in range(points):
        wavenumber = 4000.0 - 100.0 * point
        peak = math.exp(-(((wavenumber - (2400.0 + 200.0 * index)) / 350.0) ** 2))
        values.append(round(peak * (index + 1), 8))
    return values


def build_nircal(*, points: int = 8, spectra: int = 2) -> bytes:
    """Build a small NIRCal project with text wavenumbers and float64 spectra."""
    wavenumbers = [4000.0 - 100.0 * point for point in range(points)]
    header = b"NIRCAL Project File\nsynthetic BUCHI NIRCal project\n"
    header += f"{points} Values\n".encode("ascii")
    header += b"".join(
        f"{index + 1}/{value:.1f}\n".encode("ascii") for index, value in enumerate(wavenumbers)
    )
    header += b"\n38/{\nGLOBAL\n"

    body = bytearray()
    for index in range(spectra):
        body += b"\n38/{\n"
        body += f"ID/{index + 1:04d}\n".encode("ascii")
        body += b"Name/synthetic\n"
        payload = struct.pack(f"<{points}d", *_spectrum(index, points))
        body += b"\nbegin\n" + payload + b"\nend\n"
    return header + bytes(body)


def generate_buchi_nircal(path: Path | str) -> None:
    """Write a deterministic NIRCal fixture."""
    Path(path).write_bytes(build_nircal())
