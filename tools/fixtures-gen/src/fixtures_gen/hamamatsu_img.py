"""Deterministic Hamamatsu ITEX ``.img`` fixture generator.

The 64-byte header and the ``#offset,count`` calibration convention mirror the
layout parsed by ``spectra_io_hamamatsu_img.constants``.
"""

from __future__ import annotations

import math
import struct
from pathlib import Path

HEADER_SIZE = 64
HEADER_STRUCT = "<2sHhhhhhihhd4s30s"
FILE_TYPE_8BIT = 0
FILE_TYPE_16BIT = 2
FILE_TYPE_32BIT = 3


def _payload(width: int, height: int) -> list[int]:
    values = []
    for line in range(height):
        time = line / max(height - 1, 1)
        envelope = 0.35 + 0.65 * math.exp(-(((time - 0.5) / 0.35) ** 2))
        for column in range(width):
            center = width * (0.4 + 0.2 * math.sin(line))
            band = math.exp(-(((column - center) / max(width / 10.0, 1.0)) ** 2))
            values.append(int(round(60000.0 * envelope * band)))
    return values


def _comment(
    *,
    width: int,
    height: int,
    x_offset: int,
    y_offset: int,
    calibrated: bool,
) -> str:
    if calibrated:
        scaling = (
            "[Scaling]\n"
            f'ScalingXType=2,ScalingXUnit=nm,ScalingXScalingFile="#{x_offset:010d},{width}",'
            f'ScalingYType=2,ScalingYUnit=us,ScalingYScalingFile="#{y_offset:010d},{height}"'
        )
    else:
        scaling = "[Scaling]\nScalingXType=1,ScalingYType=1"
    return (
        "[Application]\n"
        "Date=02/01/2024,Time=12:34:56.789,Program=HPD-TA"
        "[Acquisition]\n"
        "ZAxisLabel=Intensity,ZAxisUnit=Count,NrExposure=1,ExposureTime=10 ms"
        "[Streak camera]\n"
        "DeviceName=C10910,MCP Gain=1.0"
        f"{scaling}"
    )


def build_img(
    *,
    width: int = 32,
    height: int = 8,
    file_type: int = FILE_TYPE_16BIT,
    calibrated: bool = True,
    descending_wavelength: bool = True,
) -> bytes:
    """Build one ITEX image with calibrated or pixel axes."""
    values = _payload(width, height)
    code = {FILE_TYPE_8BIT: "B", FILE_TYPE_16BIT: "H", FILE_TYPE_32BIT: "I"}[file_type]
    limit = {FILE_TYPE_8BIT: 255, FILE_TYPE_16BIT: 65535, FILE_TYPE_32BIT: 4294967295}[file_type]
    payload = struct.pack(f"<{len(values)}{code}", *(min(value, limit) for value in values))

    placeholder = _comment(
        width=width, height=height, x_offset=0, y_offset=0, calibrated=calibrated
    )
    payload_offset = HEADER_SIZE + len(placeholder.encode("utf-8"))
    x_offset = payload_offset + len(payload)
    y_offset = x_offset + width * 4
    comment = _comment(
        width=width,
        height=height,
        x_offset=x_offset,
        y_offset=y_offset,
        calibrated=calibrated,
    )
    if len(comment) != len(placeholder):  # pragma: no cover - fixed-width offsets
        raise ValueError("comment length drifted")

    if calibrated:
        if descending_wavelength:
            x_values = [700.0 - 10.0 * index for index in range(width)]
        else:
            x_values = [400.0 + 10.0 * index for index in range(width)]
        y_values = [0.5 * index for index in range(height)]
        tables = struct.pack(f"<{width}f", *x_values) + struct.pack(f"<{height}f", *y_values)
    else:
        tables = b""

    header = struct.pack(
        HEADER_STRUCT,
        b"IM",
        len(comment.encode("utf-8")),
        width,
        height,
        0,
        0,
        file_type,
        1,
        0,
        0,
        0.0,
        b"\x00\x00\x00\x00",
        b"\x00" * 30,
    )
    if len(header) != HEADER_SIZE:  # pragma: no cover - guarded by the struct
        raise ValueError("header length drifted")
    return header + comment.encode("utf-8") + payload + tables


def generate_hamamatsu_img(path: Path | str) -> None:
    """Write a deterministic ITEX ``.img`` fixture."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(build_img())
