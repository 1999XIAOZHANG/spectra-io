"""Deterministic Bruker OPUS fixture generator.

The OPUS container is a 24 byte header, a directory of 12 byte entries and blocks
placed at absolute offsets. This generator builds the smallest file that exercises
the whole reader: one directory block, one data-status parameter block and one
float32 data block. ``build_opus_multiblock`` extends the same layout to the
blocks a real acquisition writes: a sample spectrum, the background spectrum it
was ratioed against and the sample interferogram.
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
    compact: bool = False,
) -> bytes:
    """Build a minimal but valid OPUS acquisition block.

    ``compact=True`` labels the data block with ``pos5=4`` (compact layout).
    The payload stays a plain float32 array: the point is to hand the reader a
    block whose type says "compact" so it can reject it explicitly.
    """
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
    data_type = _encode_type(3, 0, 0, 1, 0, 4) if compact else TYPE_DATA
    directory += _struct.pack("<3i", data_type, len(data) // 4, data_start)
    directory += b"\x00" * (ENTRY_SIZE * max_blocks - len(directory))

    return header + directory + status + data


def generate_bruker_opus(path: Path | str) -> None:
    """Write a deterministic OPUS fixture."""
    Path(path).write_bytes(build_opus())


def _encode_type(
    pos0: int = 0, pos1: int = 0, pos2: int = 0, pos3: int = 0, pos4: int = 0, pos5: int = 0
) -> int:
    """Pack the six block type bit fields (mirror of the reader constants)."""
    return (
        (pos0 & 0x3)
        | ((pos1 & 0x3) << 2)
        | ((pos2 & 0x3F) << 4)
        | ((pos3 & 0x7F) << 10)
        | ((pos4 & 0x3) << 17)
        | ((pos5 & 0x7) << 19)
    )


def _gaussian(n_points: int, first: float, last: float, centre: float, width: float) -> list[float]:
    values = []
    for index in range(n_points):
        position = first + (last - first) * index / (n_points - 1)
        values.append(round(math.exp(-(((position - centre) / width) ** 2)), 8))
    return values


def build_opus_multiblock(
    *,
    n_points: int = 64,
    interferogram_points: int = 32,
    include_background_interferogram: bool = False,
    order: tuple[str, ...] = ("sample", "background", "interferogram"),
) -> bytes:
    """Build a file with a sample spectrum, a background spectrum and interferograms.

    The block types are the ones the reader maps to roles:

    * absorbance spectrum, ratioed beam (``pos1=3``, ``pos3=4``) -> ``sample``;
    * reference beam spectrum (``pos1=2``, ``pos3=1``) -> ``background``;
    * interferogram quantity (``pos3=2``) -> ``interferogram``.

    ``order`` reorders the blocks in the file; the primary signal is chosen by
    block type, not by position.
    """
    blocks: list[tuple[int, bytes]] = []
    pending: dict[str, tuple[tuple[int, int, int], bytes, bytes]] = {}

    def add(name: str, kind: tuple[int, int, int], status: bytes, data: bytes) -> None:
        pending[name] = (kind, status, data)

    sample_status = _parameters(
        [
            ("NPT", 0, n_points),
            ("FXV", 1, 4000.0),
            ("LXV", 1, 500.0),
            ("CSF", 1, 1.0),
            ("DPF", 0, 1),
            ("DXU", 4, "WN"),
            ("SNM", 2, "synthetic sample"),
        ]
    )
    sample = _gaussian(n_points, 4000.0, 500.0, 1600.0, 120.0)
    add("sample", (3, 3, 4), sample_status, struct.pack(f"<{n_points}f", *sample))

    background_status = _parameters(
        [
            ("NPT", 0, n_points),
            ("FXV", 1, 4000.0),
            ("LXV", 1, 500.0),
            ("CSF", 1, 1.0),
            ("DPF", 0, 1),
            ("DXU", 4, "WN"),
            ("SNM", 2, "synthetic background"),
        ]
    )
    background = [round(0.5 * value, 8) for value in sample]
    add("background", (3, 2, 1), background_status, struct.pack(f"<{n_points}f", *background))

    def interferogram(scale: float) -> bytes:
        step = 6.0 * math.pi / max(1, interferogram_points - 1)
        values = [round(math.sin(index * step) * scale, 8) for index in range(interferogram_points)]
        return struct.pack(f"<{interferogram_points}f", *values)

    interferogram_status = _parameters(
        [
            ("NPT", 0, interferogram_points),
            ("FXV", 1, 0.0),
            ("LXV", 1, float(interferogram_points - 1)),
            ("CSF", 1, 1.0),
            ("DPF", 0, 1),
            ("DXU", 4, "PNT"),
        ]
    )
    add("interferogram", (3, 1, 2), interferogram_status, interferogram(100.0))

    if include_background_interferogram:
        background_status_ig = _parameters(
            [
                ("NPT", 0, interferogram_points),
                ("FXV", 1, 0.0),
                ("LXV", 1, float(interferogram_points - 1)),
                ("CSF", 1, 1.0),
                ("DPF", 0, 1),
                ("DXU", 4, "PNT"),
            ]
        )
        add(
            "background_interferogram",
            (3, 2, 2),
            background_status_ig,
            interferogram(50.0),
        )

    names = [name for name in order if name in pending]
    names.extend(name for name in pending if name not in names)
    for name in names:
        pos0, pos1, quantity = pending[name][0]
        status = pending[name][1]
        data = pending[name][2]
        blocks.append((_encode_type(pos0, pos1, 1, quantity, 0, 0), status))
        blocks.append((_encode_type(pos0, pos1, 0, quantity, 0, 0), data))

    max_blocks = len(blocks) + 1
    directory_size = ENTRY_SIZE * max_blocks
    start = HEADER_SIZE + directory_size

    header = MAGIC + struct.pack("<diii", 920622.0, HEADER_SIZE, max_blocks, len(blocks))

    directory = struct.pack("<3i", TYPE_DIRECTORY, directory_size // 4, HEADER_SIZE)
    payload = b""
    for type_int, block in blocks:
        directory += struct.pack("<3i", type_int, len(block) // 4, start + len(payload))
        payload += block
    directory += b"\x00" * (directory_size - len(directory))

    return header + directory + payload
