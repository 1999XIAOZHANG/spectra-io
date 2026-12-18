"""Deterministic JASCO .jws fixture generator.

A .jws file is an OLE2 compound document. This generator writes the smallest
valid one: a header, one FAT sector, one directory sector and three streams
padded to 4096 bytes so that they all live in the main FAT (no mini stream).
"""

from __future__ import annotations

import math
import struct
from pathlib import Path

SECTOR_SIZE = 512
FREESECT = 0xFFFFFFFF
ENDOFCHAIN = 0xFFFFFFFE
FATSECT = 0xFFFFFFFD

OLE_MAGIC = bytes.fromhex("d0cf11e0a1b11ae1")

STREAM_SIZE = 4096


def _directory_entry(
    name: str,
    entry_type: int,
    start_sector: int,
    size: int,
    *,
    left: int = FREESECT,
    right: int = FREESECT,
    child: int = FREESECT,
) -> bytes:
    """Build one 128 byte directory entry."""
    raw_name = name.encode("utf-16-le") + b"\x00\x00"
    entry = bytearray(128)
    entry[0 : len(raw_name)] = raw_name
    struct.pack_into("<H", entry, 64, len(raw_name))
    entry[66] = entry_type
    entry[67] = 1  # black
    struct.pack_into("<III", entry, 68, left, right, child)
    struct.pack_into("<I", entry, 116, start_sector)
    struct.pack_into("<Q", entry, 120, size)
    return bytes(entry)


def _header(fat_sectors: int, directory_start: int) -> bytes:
    """Build the 512 byte compound document header."""
    header = bytearray(SECTOR_SIZE)
    header[0:8] = OLE_MAGIC
    struct.pack_into("<H", header, 24, 0x003E)  # minor version
    struct.pack_into("<H", header, 26, 0x0003)  # major version
    struct.pack_into("<H", header, 28, 0xFFFE)  # byte order
    struct.pack_into("<H", header, 30, 0x0009)  # sector shift: 512
    struct.pack_into("<H", header, 32, 0x0006)  # mini sector shift: 64
    struct.pack_into("<I", header, 40, 0)  # directory sector count (v3: 0)
    struct.pack_into("<I", header, 44, fat_sectors)
    struct.pack_into("<I", header, 48, directory_start)
    struct.pack_into("<I", header, 52, 0)  # transaction signature
    struct.pack_into("<I", header, 56, 4096)  # mini stream cutoff
    struct.pack_into("<I", header, 60, ENDOFCHAIN)  # first mini FAT sector
    struct.pack_into("<I", header, 64, 0)  # mini FAT sector count
    struct.pack_into("<I", header, 68, ENDOFCHAIN)  # first DIFAT sector
    struct.pack_into("<I", header, 72, 0)  # DIFAT sector count
    for index in range(109):
        value = 0 if index == 0 else FREESECT
        struct.pack_into("<I", header, 76 + 4 * index, value)
    return bytes(header)


def build_jws(
    *,
    channels: int = 1,
    points: int = 1024,
    first: float = 200.0,
    last: float = 800.0,
) -> bytes:
    """Build a minimal but valid JASCO .jws compound document."""
    data_info = bytearray(STREAM_SIZE)
    struct.pack_into("<I", data_info, 12, channels)
    struct.pack_into("<I", data_info, 20, points)
    struct.pack_into("<d", data_info, 24, first)
    struct.pack_into("<d", data_info, 32, last)

    values = []
    for channel in range(channels):
        for index in range(points):
            x = first + (last - first) * index / (points - 1)
            values.append(round(math.exp(-(((x - 500.0) / 60.0) ** 2)) * (1.0 + 0.1 * channel), 8))
    y_data = bytearray(STREAM_SIZE)
    struct.pack_into(f"<{len(values)}f", y_data, 0, *values)

    base_info = bytearray(STREAM_SIZE)
    instrument_path = "RS-1500"
    encoded = instrument_path.encode("utf-16-be")
    struct.pack_into(">H", base_info, 20, len(encoded))
    base_info[24 : 24 + len(encoded)] = encoded

    sectors_per_stream = STREAM_SIZE // SECTOR_SIZE
    streams = [bytes(data_info), bytes(y_data), bytes(base_info)]
    names = ["DataInfo", "Y-Data", "BaseInfo"]

    fat = [FREESECT] * (SECTOR_SIZE // 4)
    fat[0] = FATSECT
    fat[1] = ENDOFCHAIN

    start = 2
    starts = []
    for _ in streams:
        starts.append(start)
        for offset in range(sectors_per_stream):
            fat[start + offset] = (
                start + offset + 1 if offset + 1 < sectors_per_stream else ENDOFCHAIN
            )
        start += sectors_per_stream

    entries = [_directory_entry("Root Entry", 5, ENDOFCHAIN, 0, child=1)]
    for index, (name, stream) in enumerate(zip(names, streams, strict=True)):
        right = index + 2 if index + 1 < len(names) else FREESECT
        entries.append(_directory_entry(name, 2, starts[index], len(stream), right=right))

    directory = b"".join(entries)
    directory += b"\x00" * (SECTOR_SIZE - len(directory))

    fat_sector = b"".join(struct.pack("<I", value) for value in fat)

    out = _header(fat_sectors=1, directory_start=1) + fat_sector + directory
    for stream in streams:
        out += stream
    return out


def generate_jasco_jws(path: Path | str) -> None:
    """Write a deterministic .jws fixture."""
    Path(path).write_bytes(build_jws())
