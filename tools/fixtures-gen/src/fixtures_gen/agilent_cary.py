"""Deterministic Varian / Agilent Cary fixture generators."""

from __future__ import annotations

import math
import struct
from pathlib import Path

MAGIC = b"\x11Varian UV-VIS-NIR"

GLOBAL_END_OFFSET = 0x5D
GLOBAL_START_OFFSET = 0x61
GLOBAL_POINTS_OFFSET = 0x6D

METADATA_SIZE = 256


def _global_header(*, n_points: int, start: float, stop: float) -> bytes:
    header = bytearray(GLOBAL_POINTS_OFFSET + 4)
    header[: len(MAGIC)] = MAGIC
    struct.pack_into("<f", header, GLOBAL_END_OFFSET, stop)
    struct.pack_into("<f", header, GLOBAL_START_OFFSET, start)
    struct.pack_into("<i", header, GLOBAL_POINTS_OFFSET, n_points)
    return bytes(header)


def _metadata_block(
    *,
    title: str,
    instrument: str,
    software: str,
    start: float,
    stop: float,
    interval: float,
) -> bytes:
    tokens = [
        f"Sample Title: {title}",
        f"Instrument: {instrument}",
        f"Scan Software Version: {software}",
        f"Start (nm): {start:g}",
        f"Stop (nm): {stop:g}",
        f"UV-Vis Data Interval (nm): {interval:g}",
        "Collection Time: 2026-01-01 00:00:00",
        "Baseline Correction: None",
    ]
    block = bytearray(METADATA_SIZE)
    position = 0
    for token in tokens:
        payload = token.encode("latin-1") + b"\x00"
        if position + len(payload) > METADATA_SIZE:
            break
        block[position : position + len(payload)] = payload
        position += len(payload)
    return bytes(block)


def spectrum_axis(
    *,
    n_points: int = 64,
    start: float = 800.0,
    stop: float = 200.0,
) -> list[float]:
    """The wavelength values of one deterministic scan."""
    if n_points < 2:
        return [start]
    return [start + (stop - start) * index / (n_points - 1) for index in range(n_points)]


def spectrum_values(
    *,
    n_points: int = 64,
    start: float = 800.0,
    stop: float = 200.0,
    peak: float = 500.0,
    width: float = 60.0,
    scale: float = 1.0,
) -> list[float]:
    """A deterministic Gaussian absorbance band."""
    values = []
    for wavelength in spectrum_axis(n_points=n_points, start=start, stop=stop):
        values.append(scale * math.exp(-(((wavelength - peak) / width) ** 2)))
    return values


def build_cary(
    *,
    spectra: list[tuple[str, float]] | None = None,
    n_points: int = 64,
    start: float = 800.0,
    stop: float = 200.0,
    instrument: str = "Cary 50",
    software: str = "3.00(182)",
) -> bytes:
    """Build a Cary file; one tuple per spectrum, ``(title, scale)``."""
    if spectra is None:
        spectra = [("Sample", 1.0)]
    out = bytearray(_global_header(n_points=n_points, start=start, stop=stop))
    interval = abs(stop - start) / max(1, n_points - 1)
    for title, scale in spectra:
        out += _metadata_block(
            title=title,
            instrument=instrument,
            software=software,
            start=start,
            stop=stop,
            interval=interval,
        )
        values = spectrum_values(
            n_points=n_points,
            start=start,
            stop=stop,
            scale=scale,
        )
        pairs: list[float] = []
        for wavelength, absorbance in zip(
            spectrum_axis(n_points=n_points, start=start, stop=stop),
            values,
            strict=False,
        ):
            pairs.extend((wavelength, absorbance))
        out += struct.pack(f"<{len(pairs)}f", *pairs)
    return bytes(out)


def build_bsw(
    *,
    n_spectra: int = 3,
    n_points: int = 64,
    start: float = 800.0,
    stop: float = 200.0,
) -> bytes:
    """Build a batch file with several spectra."""
    spectra = [(f"Sample {index + 1}", 1.0 + 0.25 * index) for index in range(n_spectra)]
    return build_cary(spectra=spectra, n_points=n_points, start=start, stop=stop)


def generate_agilent_cary(path: Path | str) -> None:
    """Write a deterministic single-spectrum .dsw file."""
    Path(path).write_bytes(build_cary())
