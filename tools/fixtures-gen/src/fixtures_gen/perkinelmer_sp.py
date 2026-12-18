"""Deterministic PerkinElmer .sp fixture generator (binary and ASCII)."""

from __future__ import annotations

import math
import struct
from pathlib import Path

MAGIC = b"PEPE"
DESCRIPTION = b"PEPE2D constant interval DataSet file"

BLOCK_DATASET = 120

ABSCISSA_RANGE = 35698
ORDINATE_RANGE = 35699
INTERVAL = 35700
NUM_POINTS = 35701
X_AXIS_LABEL = 35703
Y_AXIS_LABEL = 35704
FILE_TYPE = 35707
DATA = 35708
NAME = 35709

TYPE_ENUM = 0x7515
TYPE_COORD_ARRAY = 0x7516
TYPE_COORD = 0x751B
TYPE_COORD_RANGE = 0x751D
TYPE_CHAR = 0x7523
TYPE_LONG = 0x752B
TYPE_UINT = 0x752C


def _block(block_id: int, payload: bytes) -> bytes:
    return struct.pack("<Hi", block_id, len(payload)) + payload


def _char(text: str) -> bytes:
    raw = text.encode("latin-1")
    return struct.pack("<H", 0x7523) + struct.pack("<H", len(raw)) + raw


def build_binary_sp(*, n_points: int = 256, first: float = 4000.0, last: float = 700.0) -> bytes:
    """Build a binary PEPE .sp file."""
    step = (last - first) / (n_points - 1)
    values = [
        round(math.exp(-((((first + step * i) - 1600.0) / 150.0) ** 2)), 8) for i in range(n_points)
    ]
    data = struct.pack(f"<{n_points}d", *values)

    members = b"".join(
        [
            _block(ABSCISSA_RANGE, struct.pack("<H2d", TYPE_COORD_RANGE, first, last)),
            _block(ORDINATE_RANGE, struct.pack("<H2d", TYPE_COORD_RANGE, 0.0, 1.0)),
            _block(INTERVAL, struct.pack("<Hd", TYPE_COORD, step)),
            _block(NUM_POINTS, struct.pack("<Hi", TYPE_LONG, n_points)),
            _block(X_AXIS_LABEL, _char("cm-1")),
            _block(Y_AXIS_LABEL, _char("A")),
            _block(FILE_TYPE, _char("Spectrum")),
            _block(DATA, struct.pack("<HI", TYPE_COORD_ARRAY, len(data)) + data),
            _block(NAME, _char("C:\\synthetic\\strip.sp")),
        ]
    )

    out = MAGIC + DESCRIPTION.ljust(40, b"\x00")
    out += _block(BLOCK_DATASET, members)
    return out


def build_ascii_sp(*, n_points: int = 64, first: float = 780.0, step: float = -5.0) -> bytes:
    """Build an ASCII (PEDS) .sp file."""
    lines = [
        "PE UV       SUBTECH     SPECTRUM    ASCII       PEDS        4.00",
        "-1",
        "synthetic.sp",
        "01/02/2024",
        "10:20:30",
        "01/02/2024",
        "10:20:31",
        "Analyst",
        "Instrument parameters",
        "#HDR",
        "-1",
        "-1",
        "#GR",
        "nm",
        "A",
        "1",
        "0",
        str(first),
        str(step),
        str(n_points),
        "8",
        "0",
        "0",
        "#DATA",
    ]
    for index in range(n_points):
        x = first + step * index
        y = math.exp(-(((x - 500.0) / 60.0) ** 2))
        lines.append(f"{round(x, 6)}\t{round(y, 8)}")
    return ("\r\n".join(lines) + "\r\n").encode("latin-1")


def generate_perkinelmer_sp(path: Path | str) -> None:
    """Write a deterministic .sp fixture."""
    Path(path).write_bytes(build_binary_sp())
