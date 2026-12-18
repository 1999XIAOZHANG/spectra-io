"""Deterministic Bruker OPUS fixture generator.

The OPUS container is a 24 byte header, a directory of 12 byte entries and blocks
placed at absolute offsets. This generator builds the smallest file that exercises
the whole reader: one directory block, one data-status parameter block and one
float32 data block.
"""

from __future__ import annotations

import math
import struct
from pathlib import Path

MAGIC = b"\x0a\x0a\xfe\xfe"
HEADER_SIZE = 24
ENTRY_SIZE = 12

#: Block type codes: directory, data-status parameter block, data block.
TYPE_DIRECTORY = 0x00003400
TYPE_DATA_STATUS = 0x00000417
TYPE_DATA = 0x00000407


def _param(key: str, dtype: int, value) -> bytes:
    """Encode one parameter entry: 3 byte key, type, size, value."""
    if dtype == 0:
        raw = struct.pack("<i", int(value))
    elif dtype == 1:
        raw = struct.pack("<d", float(value))
    else:
        raw = str(value).encode("latin-1") + b"\x00"
        if len(raw) % 2:
            raw += b"\x00"
    size = len(raw) // 2
    return key.encode("ascii")[:3].ljust(3, b" ") + b"\x00" + struct.pack("<2h", dtype, size) + raw


def _parameters(entries: list[tuple[str, int, object]]) -> bytes:
    """Encode a parameter block, terminated by an END entry."""
    block = b"".join(_param(key, dtype, value) for key, dtype, value in entries)
    return block + b"END" + b"\x00" + struct.pack("<2h", 0, 0)


def build_opus(
    *,
    n_points: int = 512,
    first: float = 4000.0,
    last: float = 500.0,
    scaling: float = 1.0,
    x_unit: str = "WN",
) -> bytes:
    """Build a minimal but valid OPUS acquisition block."""
    status = _parameters(
        [
            ("NPT", 0, n_points),
            ("FXV", 1, first),
            ("LXV", 1, last),
            ("CSF", 1, scaling),
            ("DPF", 0, 1),
            ("DXU", 4, x_unit),
        ]
    )

    values = [
        round(
            math.exp(-((((first + (last - first) * i / (n_points - 1)) - 1600.0) / 120.0) ** 2)), 8
        )
        for i in range(n_points)
    ]
    import struct as _struct

    data = _struct.pack(f"<{n_points}f", *values)

    max_blocks = 4
    directory_size = ENTRY_SIZE * max_blocks
    status_start = HEADER_SIZE + directory_size
    data_start = status_start + len(status)

    header = MAGIC + _struct.pack("<diii", 920622.0, HEADER_SIZE, max_blocks, 3)

    directory = _struct.pack(
        "<3i",
        TYPE_DIRECTORY,
        directory_size // 4,
        HEADER_SIZE,
    )
    directory += _struct.pack("<3i", TYPE_DATA_STATUS, len(status) // 4, status_start)
    directory += _struct.pack("<3i", TYPE_DATA, len(data) // 4, data_start)
    directory += b"\x00" * (ENTRY_SIZE * max_blocks - len(directory))

    return header + directory + status + data


def generate_bruker_opus(path: Path | str) -> None:
    """Write a deterministic OPUS fixture."""
    Path(path).write_bytes(build_opus())
