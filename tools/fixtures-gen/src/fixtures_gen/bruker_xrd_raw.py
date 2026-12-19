"""Deterministic Bruker RAW v4 fixture generator.

The file follows the v4 segment chain rather than a fixed table of offsets:

    0x00  61-byte preamble: magic, uint32 flag, date "YYYYMMDD", time "HHMMSS"
    0x3D  key/value segments (USER, SITE, SAMPLEID, COMMENT, CREATOR)
           source segment: five tube wavelengths, then the anode symbol
           range marker 0: scan type, start, step, point count, step time,
           generator settings, wavelength, datum size, header size
           drive records (Theta at half the start, 2Theta at the start)
           intensity records: float32 counts + int32 trailer

Every number is written with ``struct`` so the bytes are stable across runs.
"""

from __future__ import annotations

import math
import struct
from pathlib import Path

#: 8-byte magic, including the NUL the reference implementation checks.
MAGIC = b"RAW4.00\x00"

#: Fixed preamble length before the first segment.
PREAMBLE_SIZE = 61

#: Segment type codes.
SEGMENT_KEYVALUE = 10
SEGMENT_SOURCE = 30
SEGMENT_DRIVE = 50

#: Peak positions, widths and heights of the synthetic pattern.
PEAKS = (
    (21.4, 0.20, 900.0),
    (27.2, 0.16, 420.0),
    (35.0, 0.22, 260.0),
)

#: Tube wavelengths written into the source segment, in file order.
TUBE_WAVELENGTHS = {
    "Cu": (1.541874, 1.540598, 1.544426, 1.392250, 0.5),
    "Mo": (0.711464, 0.709319, 0.713609, 0.632305, 0.5),
    "Co": (1.790260, 1.788996, 1.792850, 1.620830, 0.5),
}


def intensity(angle: float) -> float:
    """One synthetic count value, before the float32 rounding the format applies."""
    total = 40.0 + 0.15 * angle
    for centre, width, height in PEAKS:
        total += height * math.exp(-0.5 * ((angle - centre) / width) ** 2)
    return total


def angles(*, start: float, step: float, points: int) -> list[float]:
    return [start + step * index for index in range(points)]


def _segment(kind: int, payload: bytes) -> bytes:
    return struct.pack("<II", kind, 8 + len(payload)) + payload


def _keyvalue(key: str, value: str) -> bytes:
    payload = b"\0" * 4 + key.encode("latin-1").ljust(24, b"\0") + value.encode("latin-1")
    return _segment(SEGMENT_KEYVALUE, payload)


def _source(anode: str) -> bytes:
    waves = TUBE_WAVELENGTHS[anode]
    payload = (
        b"\0" * 64
        + struct.pack("<5d", *waves)
        + b"\0" * 4
        + anode.encode("latin-1").ljust(4, b"\0")
    )
    return _segment(SEGMENT_SOURCE, payload)


def _drive(name: str, flag: int, position: float) -> bytes:
    payload = (
        struct.pack("<I", flag)
        + name.encode("latin-1").ljust(24, b"\0")
        + b"\0" * 20
        + struct.pack("<d", position)
    )
    return _segment(SEGMENT_DRIVE, payload)


def _records(values: list[float], *, datum_size: int) -> bytes:
    body = bytearray()
    trailer = datum_size - 4
    for value in values:
        body += struct.pack("<f", value)
        if trailer >= 4:
            body += struct.pack("<i", 1)
            body += b"\0" * (trailer - 4)
        else:
            body += b"\0" * trailer
    return bytes(body)


def _range(
    *,
    start: float,
    step: float,
    points: int,
    anode: str,
    scan_type: str,
    scan_drive: str,
    datum_size: int,
    step_time_ms: float,
    generator_kv: float,
    generator_ma: float,
    flag_scanned: bool,
) -> bytes:
    drives = _drive("Theta", 0, start / 2.0) + _drive(scan_drive, 1 if flag_scanned else 0, start)
    header_size = len(drives)

    head = bytearray(72)
    struct.pack_into("<I", head, 0, 0)
    head[32:56] = scan_type.encode("latin-1").ljust(24, b"\0")

    block = bytearray(88)
    struct.pack_into("<dd", block, 0, start, step)
    struct.pack_into("<I", block, 16, points)
    struct.pack_into("<f", block, 20, step_time_ms)
    struct.pack_into("<ff", block, 28, generator_kv, generator_ma)
    struct.pack_into("<d", block, 40, TUBE_WAVELENGTHS[anode][1])
    struct.pack_into("<II", block, 64, datum_size, header_size)

    values = [intensity(value) for value in angles(start=start, step=step, points=points)]
    return bytes(head) + bytes(block) + drives + _records(values, datum_size=datum_size)


def build_bruker_raw(
    *,
    points: int = 1501,
    start: float = 10.0,
    step: float = 0.02,
    anode: str = "Cu",
    datum_size: int = 8,
    scan_type: str = "Locked Coupled",
    scan_drive: str = "2Theta",
    step_time_ms: float = 500.0,
    ranges: int = 1,
    second_start: float = 40.0,
    flag_scanned: bool = True,
) -> bytes:
    """Build one deterministic RAW4.00 file with one or two ranges."""
    preamble = bytearray(PREAMBLE_SIZE)
    preamble[0:8] = MAGIC
    struct.pack_into("<I", preamble, 8, 0)
    preamble[12:20] = b"20260101"
    preamble[20:28] = b"12000000"

    segments = (
        _keyvalue("USER", "spectra-io")
        + _keyvalue("SITE", "synthetic")
        + _keyvalue("SAMPLEID", "SYNTHETIC-RAW")
        + _keyvalue("COMMENT", "synthetic v4")
        + _keyvalue("CREATOR", "spectra-io fixtures-gen")
        + _source(anode)
    )

    blocks = [
        _range(
            start=start,
            step=step,
            points=points,
            anode=anode,
            scan_type=scan_type,
            scan_drive=scan_drive,
            datum_size=datum_size,
            step_time_ms=step_time_ms,
            generator_kv=40.0,
            generator_ma=30.0,
            flag_scanned=flag_scanned,
        )
    ]
    if ranges > 1:
        blocks.append(
            _range(
                start=second_start,
                step=step,
                points=max(2, points // 2),
                anode=anode,
                scan_type=scan_type,
                scan_drive=scan_drive,
                datum_size=datum_size,
                step_time_ms=step_time_ms,
                generator_kv=40.0,
                generator_ma=30.0,
                flag_scanned=flag_scanned,
            )
        )

    return bytes(preamble) + segments + b"".join(blocks)


def build_raw_version(magic: bytes, *, size: int = 256) -> bytes:
    """A short file with the given version magic, for the rejection tests."""
    body = bytearray(size)
    body[0 : len(magic)] = magic
    return bytes(body)


def generate_bruker_xrd_raw(path: Path | str) -> None:
    """Write a deterministic RAW4.00 fixture."""
    Path(path).write_bytes(build_bruker_raw())
