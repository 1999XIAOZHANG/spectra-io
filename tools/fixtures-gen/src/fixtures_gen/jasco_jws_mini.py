"""Build a .jws file whose streams live in the mini stream.

Real JASCO files keep their small streams (DataInfo, BaseInfo) in the mini
stream, which uses a separate allocation table. This fixture exercises that
path of the compound document reader.
"""

from __future__ import annotations

import math
import struct
from pathlib import Path

SECTOR_SIZE = 512
MINI_SECTOR_SIZE = 64

FREESECT = 0xFFFFFFFF
ENDOFCHAIN = 0xFFFFFFFE
FATSECT = 0xFFFFFFFD

OLE_MAGIC = bytes.fromhex("d0cf11e0a1b11ae1")


def _directory_entry(name, entry_type, start, size, left=FREESECT, right=FREESECT, child=FREESECT):
    """One 128 byte directory entry."""
    raw_name = name.encode("utf-16-le") + b"\x00\x00"
    entry = bytearray(128)
    entry[0 : len(raw_name)] = raw_name
    struct.pack_into("<H", entry, 64, len(raw_name))
    entry[66] = entry_type
    entry[67] = 1
    struct.pack_into("<III", entry, 68, left, right, child)
    struct.pack_into("<I", entry, 116, start)
    struct.pack_into("<Q", entry, 120, size)
    return bytes(entry)


def _values(n_points: int, first: float, last: float) -> list[float]:
    """A deterministic two peak spectrum."""
    values = []
    for point in range(n_points):
        x = first + (last - first) * point / (n_points - 1)
        peak = math.exp(-(((x - 500.0) / 60.0) ** 2))
        values.append(round(peak, 8))
    return values


def build_jws_mini(*, n_points: int = 512, first: float = 200.0, last: float = 800.0) -> bytes:
    """Build a .jws whose three streams all live in the mini stream."""
    data_info = bytearray(64)
    struct.pack_into("<I", data_info, 12, 1)  # channels
    struct.pack_into("<I", data_info, 20, n_points)
    struct.pack_into("<d", data_info, 24, first)
    struct.pack_into("<d", data_info, 32, last)

    y_data = struct.pack(f"<{n_points}f", *_values(n_points, first, last))

    base_info = bytearray(64)
    instrument_path = "RS-1500"
    encoded = instrument_path.encode("utf-16-be")
    struct.pack_into(">H", base_info, 20, len(encoded))
    base_info[24 : 24 + len(encoded)] = encoded

    streams = [bytes(data_info), y_data, bytes(base_info)]
    mini_sector_counts = [
        max(1, (len(stream) + MINI_SECTOR_SIZE - 1) // MINI_SECTOR_SIZE) for stream in streams
    ]

    mini_stream = bytearray()
    mini_starts = []
    for stream, count in zip(streams, mini_sector_counts, strict=True):
        mini_starts.append(len(mini_stream) // MINI_SECTOR_SIZE)
        mini_stream += stream.ljust(count * MINI_SECTOR_SIZE, b"\x00")

    mini_fat = []
    for count in mini_sector_counts:
        start = len(mini_fat)
        for offset in range(count):
            mini_fat.append(start + offset + 1 if offset + 1 < count else ENDOFCHAIN)

    mini_stream_sectors = (len(mini_stream) + SECTOR_SIZE - 1) // SECTOR_SIZE

    fat_sector = 0
    directory_sector = 1
    mini_fat_sector = 2
    mini_stream_start = 3

    fat = [FREESECT] * (SECTOR_SIZE // 4)
    fat[fat_sector] = FATSECT
    fat[directory_sector] = ENDOFCHAIN
    fat[mini_fat_sector] = ENDOFCHAIN
    for offset in range(mini_stream_sectors):
        index = mini_stream_start + offset
        fat[index] = index + 1 if offset + 1 < mini_stream_sectors else ENDOFCHAIN

    header = bytearray(SECTOR_SIZE)
    header[0:8] = OLE_MAGIC
    struct.pack_into("<H", header, 24, 0x003E)
    struct.pack_into("<H", header, 26, 0x0003)
    struct.pack_into("<H", header, 28, 0xFFFE)
    struct.pack_into("<H", header, 30, 0x0009)
    struct.pack_into("<H", header, 32, 0x0006)
    struct.pack_into("<I", header, 40, 0)
    struct.pack_into("<I", header, 44, 1)
    struct.pack_into("<I", header, 48, directory_sector)
    struct.pack_into("<I", header, 56, 4096)
    struct.pack_into("<I", header, 60, mini_fat_sector)
    struct.pack_into("<I", header, 64, 1)
    struct.pack_into("<I", header, 68, ENDOFCHAIN)
    struct.pack_into("<I", header, 72, 0)
    for index in range(109):
        struct.pack_into("<I", header, 76 + 4 * index, fat_sector if index == 0 else FREESECT)

    entries = [
        _directory_entry("Root Entry", 5, mini_stream_start, len(mini_stream), child=1),
        _directory_entry("DataInfo", 2, mini_starts[0], len(streams[0]), right=2),
        _directory_entry("Y-Data", 2, mini_starts[1], len(streams[1]), right=3),
        _directory_entry("BaseInfo", 2, mini_starts[2], len(streams[2])),
    ]
    directory = b"".join(entries).ljust(SECTOR_SIZE, b"\x00")

    mini_fat_sector_data = b"".join(struct.pack("<I", value) for value in mini_fat)
    mini_fat_sector_data = mini_fat_sector_data.ljust(SECTOR_SIZE, b"\xff")

    fat_sector_data = b"".join(struct.pack("<I", value) for value in fat)

    out = bytes(header) + fat_sector_data + directory + mini_fat_sector_data
    out += bytes(mini_stream).ljust(mini_stream_sectors * SECTOR_SIZE, b"\x00")
    return out


def generate_jasco_jws_mini(path: Path | str) -> None:
    """Write a deterministic .jws fixture that uses the mini stream."""
    Path(path).write_bytes(build_jws_mini())
