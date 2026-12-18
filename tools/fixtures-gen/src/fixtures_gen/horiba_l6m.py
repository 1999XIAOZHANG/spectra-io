"""Deterministic Horiba LabSpec 6 ``.l6m`` fixture generator."""

from __future__ import annotations

import math
import struct
from pathlib import Path

MAGIC = b"LabSpec6"

TYPE_TAG = b"typm\x01\x00\x00\x00"
UNIT_TAG = b"uni\x7c\x01\x00\x00\x00"
COUNT_TAG = bytes.fromhex("dbd46c7d")
DATA_TAG = bytes.fromhex("e374616d")


def _block(label: str, unit: str, values: list[float]) -> bytes:
    """One tagged float32 payload."""
    out = bytearray()
    out += TYPE_TAG + label.encode("ascii") + b"\x00"
    out += b"\x00" * 6
    out += UNIT_TAG + unit.encode("ascii") + b"\x00"
    out += b"\x00" * 6
    out += COUNT_TAG + b"\x00" * 8 + struct.pack("<I", len(values))
    out += DATA_TAG + b"\x00" * 12 + struct.pack(f"<{len(values)}f", *values)
    return bytes(out)


def _spectrum(points: int, index: int) -> list[float]:
    values = []
    for point in range(points):
        peak = math.exp(-(((point - (3 + index)) / 2.5) ** 2))
        values.append(round(10.0 + 900.0 * peak, 6))
    return values


def build_l6m(
    *,
    points: int = 12,
    spectra: int = 4,
    x_points: int = 2,
    y_points: int = 2,
    unit: str = "cm-1",
    start: float = 1000.0,
    step: float = 2.0,
) -> bytes:
    """Build a LabSpec 6 style container with one map."""
    if x_points * y_points != spectra:
        raise ValueError("the map axes must multiply to the spectrum count")
    body = bytearray(MAGIC + b"\x00" * 40)
    axis = [round(start + step * point, 6) for point in range(points)]
    intensity: list[float] = []
    for index in range(spectra):
        intensity.extend(_spectrum(points, index))
    body += _block("Spectr", unit, axis)
    body += _block("Intens", "counts", intensity)
    body += _block("X", "um", [0.5 * index for index in range(x_points)])
    body += _block("Y", "um", [10.0 + 0.5 * index for index in range(y_points)])
    return bytes(body)


def generate_horiba_l6m(path: Path | str) -> None:
    """Write a deterministic LabSpec 6 map fixture."""
    Path(path).write_bytes(build_l6m())
