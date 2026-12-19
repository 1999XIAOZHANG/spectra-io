"""Deterministic Avantes binary fixture generator."""

from __future__ import annotations

import math
import struct
from pathlib import Path

#: Size of the legacy AvaSoft 6/7 header, in bytes.
LEGACY_HEADER_BYTES = 400

#: Size of one AvaSoft 8 subfile header, in bytes.
AVS8_HEADER_BYTES = 322

#: Trailer that follows every AvaSoft 8 subfile.
AVS8_TRAILER_BYTES = 10


def _spectrum(points: int, index: int) -> list[float]:
    values = []
    for point in range(points):
        peak = math.exp(-(((point - (4 + 2 * index)) / 5.0) ** 2))
        values.append(round(peak, 8))
    return values


def build_legacy(*, mode: str = "trm", points: int = 16, channels: int = 3) -> bytes:
    """Build an AvaSoft 6/7 legacy record.

    ``mode`` selects the payload layout: ``trm``/``abs`` store interleaved
    scope, white and dark channels, the raw modes store one channel plus
    trailing acquisition values. ``channels=1`` writes the already processed
    value only, the variant some exports use instead of the triplet.
    """
    first_pixel = 3
    last_pixel = first_pixel + points - 1
    header = [0.0] * (LEGACY_HEADER_BYTES // 4)
    header[0] = 70.0
    header[1] = 3001.0
    header[74] = 275.27
    header[75] = 0.62
    header[76] = 0.0
    header[77] = 0.0
    header[78] = 0.0
    header[79] = float(first_pixel)
    header[80] = float(last_pixel)
    header[81] = 1.0

    white = [800.0 + 10.0 * point for point in range(points)]
    dark = [20.0 for _ in range(points)]
    payload: list[float] = []
    if mode in ("trm", "abs") and channels == 1:
        payload.extend(35.0 + float(point) for point in range(points))
    elif mode in ("trm", "abs"):
        for point in range(points):
            ratio = 0.35 + 0.01 * point
            scope = dark[point] + ratio * (white[point] - dark[point])
            payload.extend([scope, white[point], dark[point]])
    elif mode == "ref":
        payload.extend(white)
        payload.extend([0.0, 0.0, 0.0])
    elif mode == "drk":
        payload.extend(dark)
        payload.extend([0.0, 0.0, 0.0])
    else:
        payload.extend(white)
        payload.extend([1.0, 2.0, 3.0])
    return struct.pack(f"<{len(header)}f", *header) + struct.pack(f"<{len(payload)}f", *payload)


def build_avasoft8(
    *,
    points: int = 16,
    mode: int = 2,
    subfiles: int = 1,
    magic: bytes = b"AVS84",
    lanes: int = 4,
) -> bytes:
    """Build an AvaSoft 8 container with one or more subfiles.

    ``lanes`` limits the payload to the first N float32 vectors (x, scope,
    dark, reference), which reproduces the older ``AVS82`` subfiles that carry
    fewer lanes.
    """
    out = bytearray(magic)
    out.append(subfiles)
    for subfile in range(subfiles):
        first_pixel = 2
        last_pixel = first_pixel + points - 1
        x = [275.0 + 0.6 * point for point in range(points)]
        white = [900.0 + 5.0 * point for point in range(points)]
        dark = [30.0 for _ in range(points)]
        scope = [
            dark[point] + (0.4 + 0.05 * subfile) * (white[point] - dark[point])
            for point in range(points)
        ]
        reference = white

        header = bytearray(AVS8_HEADER_BYTES)
        struct.pack_into("<H", header, 83, first_pixel)
        struct.pack_into("<H", header, 85, last_pixel)
        header[5] = mode

        payload = b"".join(
            struct.pack(f"<{points}f", *lane)
            for lane in (x, scope, dark, reference)[:lanes]
        )
        struct.pack_into("<I", header, 0, len(header) + len(payload) - AVS8_TRAILER_BYTES)
        out += header + payload
    return bytes(out)


def generate_avantes_binary(path: Path | str) -> None:
    """Write a deterministic transmittance fixture in the legacy layout."""
    Path(path).write_bytes(build_legacy(mode="trm"))
