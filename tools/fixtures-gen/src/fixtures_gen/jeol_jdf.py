"""Deterministic JEOL Delta JDF 1D FID fixture generator.

The file follows the documented layout rather than a fixed blob:

    0x0000  1360-byte big-endian header (identifier, endian byte, version,
            axis types, units, points, section offsets)
    0x0550  parameter table: 16-byte header, then 64-byte entries
    ...     data: float32 or float64, one section for Real, two for Complex

The header is always big-endian. The endian byte selects the byte order of the
parameter table and the data, mirroring the format's two-endianness quirk.

Every number is written with ``struct`` so the bytes are stable across runs.
"""

from __future__ import annotations

import math
import struct
from pathlib import Path

FILE_IDENTIFIER = b"JEOL.NMR"
HEADER_SIZE = 1360
AXIS_COUNT = 8
PARAM_ENTRY_SIZE = 64
#: Unit descriptor codes used by the synthetic file.
UNIT_PREFIX_NONE = 0
UNIT_PREFIX_MICRO = 2
UNIT_SECOND = 28
UNIT_HERTZ = 13
UNIT_PPM = 26
UNIT_CELSIUS = 4
UNIT_TESLA = 31

#: Axis type codes.
AXIS_REAL = 1
AXIS_TPPI = 2
AXIS_COMPLEX = 3

#: Data type codes (high two bits of the data-kind byte).
DATA_TYPE_64BIT = 0
DATA_TYPE_32BIT = 1

#: Peak of the synthetic FID, in arbitrary intensity units.
AMPLITUDE = 1000.0
#: Frequency of the synthetic oscillation, in Hz.
OSCILLATION_HZ = 123.0
#: Phase of the synthetic oscillation, in radians.
PHASE = 0.1


def fid_values(
    points: int = 256, sweep_hz: float = 10000.0, imaginary: bool = False
) -> list[float]:
    """One deterministic, decaying, oscillating FID component."""
    values = []
    for index in range(points):
        time = index / sweep_hz
        envelope = math.exp(-index / (points * 0.35))
        angle = 2.0 * math.pi * OSCILLATION_HZ * time + PHASE
        carrier = math.sin(angle) if imaginary else math.cos(angle)
        values.append(AMPLITUDE * envelope * carrier)
    return values


def _unit(prefix: int, base: int, power: int = 1) -> bytes:
    return bytes((((prefix << 4) | power) & 0xFF, base & 0xFF))


def _entry(
    name: str,
    value: object,
    value_type: int,
    *,
    prefix: int = UNIT_PREFIX_NONE,
    base: int = 0,
    order: str,
) -> bytes:
    entry = bytearray(PARAM_ENTRY_SIZE)
    struct.pack_into(order + "h", entry, 4, 0)
    first = _unit(prefix, base)
    entry[6] = first[0]
    entry[7] = first[1]
    if value_type == 0:
        entry[16:32] = str(value).encode("ascii")[:16].ljust(16, b" ")
    elif value_type == 1:
        struct.pack_into(order + "i", entry, 16, int(value))
    elif value_type == 2:
        struct.pack_into(order + "d", entry, 16, float(value))
    else:
        raise ValueError(f"unsupported fixture value type {value_type}")
    struct.pack_into(order + "i", entry, 32, value_type)
    entry[36:64] = name.encode("ascii")[:28].ljust(28, b" ")
    return bytes(entry)


def _parameters(
    *,
    points: int,
    sweep_hz: float,
    nucleus: str,
    order: str,
    include_sweep: bool,
) -> list[bytes]:
    entries = [
        _entry("SCANS", 8, 1, order=order),
        _entry("X_POINTS", points, 1, order=order),
        _entry("X_DOMAIN", nucleus, 0, order=order),
        _entry("X_OFFSET", 9.0, 2, base=UNIT_PPM, order=order),
        _entry("X_FREQ", 400_000_000.0, 2, base=UNIT_HERTZ, order=order),
        _entry("X_SWEEP_CLIPPED", sweep_hz * 0.8, 2, base=UNIT_HERTZ, order=order),
        _entry("X_RESOLUTION", sweep_hz / points, 2, base=UNIT_HERTZ, order=order),
        _entry("X_ACQ_TIME", points / sweep_hz, 2, base=UNIT_SECOND, order=order),
        _entry("FILTER_FACTOR", 16, 1, order=order),
        _entry("sample_id", "SYNTHETIC-JDF", 0, order=order),
        _entry("solvent", "DMSO-D6", 0, order=order),
        _entry("experiment", "single_pulse_dec", 0, order=order),
        _entry("probe_id", 2774.0, 2, order=order),
        _entry("temp_get", 25.0, 2, base=UNIT_CELSIUS, order=order),
        _entry("field_strength", 9.389766, 2, base=UNIT_TESLA, order=order),
        _entry("relaxation_delay", 56.0, 2, base=UNIT_SECOND, order=order),
        _entry("x90", 6.618, 2, prefix=UNIT_PREFIX_MICRO, base=UNIT_SECOND, order=order),
        _entry("decimation_rate", 0.0, 2, order=order),
    ]
    if include_sweep:
        entries.insert(5, _entry("X_SWEEP", sweep_hz, 2, base=UNIT_HERTZ, order=order))
    return entries


def _date_bytes(year: int = 2026, month: int = 1, day: int = 1) -> bytes:
    offset = year - 1990
    first = (offset << 1) | ((month >> 3) & 1)
    second = (month & 0b111) << 5
    return bytes((first & 0xFF, second & 0xFF, day & 0b1_1111, 0))


def _header(
    *,
    endian: str,
    points: int,
    sweep_hz: float,
    data_type: int,
    data_format: int,
    dimension: int,
    axis_type: int,
    unit_base: int,
    param_start: int,
    param_length: int,
    data_start: int,
    data_length: int,
    title: str,
    include_axis_stop: bool,
) -> bytes:
    header = bytearray(HEADER_SIZE)
    header[0:8] = FILE_IDENTIFIER
    header[8] = 1 if endian == "little" else 0
    header[9] = 1
    struct.pack_into(">H", header, 10, 2)
    header[12] = dimension
    header[13] = 0x80
    header[14] = (data_type << 6) | data_format
    header[15] = 20
    header[24] = axis_type
    header[32] = (UNIT_PREFIX_NONE << 4) | 1
    header[33] = unit_base
    header[48 : 48 + len(title)] = title.encode("ascii")[:124]

    struct.pack_into(">8I", header, 176, points, 1, 1, 1, 1, 1, 1, 1)
    struct.pack_into(">8I", header, 208, 0, 0, 0, 0, 0, 0, 0, 0)
    struct.pack_into(">8I", header, 240, points - 1, 0, 0, 0, 0, 0, 0, 0)
    struct.pack_into(">8d", header, 272, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    stop = (points - 1) / sweep_hz if include_axis_stop else 0.0
    struct.pack_into(">8d", header, 336, stop, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)

    header[400:404] = _date_bytes()
    header[404:408] = _date_bytes()
    header[408:424] = b"synthetic-node".ljust(16, b"\x00")
    header[424:552] = b"spectra-io fixtures-gen".ljust(128, b"\x00")
    header[552:680] = b"spectra-io".ljust(128, b"\x00")
    header[680:808] = b"synthetic 1D JEOL JDF fixture".ljust(128, b"\x00")
    header[808:840] = b"Proton".ljust(32, b"\x00")
    struct.pack_into(">8d", header, 1064, 400.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)

    struct.pack_into(">I", header, 1212, param_start)
    struct.pack_into(">I", header, 1216, param_length)
    struct.pack_into(">I", header, 1284, data_start)
    struct.pack_into(">Q", header, 1288, data_length)
    struct.pack_into(">Q", header, 1320, param_start + param_length + data_length)
    return bytes(header)


def build_jeol_jdf(
    *,
    points: int = 256,
    sweep_hz: float = 10000.0,
    nucleus: str = "1H",
    complex_axis: bool = True,
    data_type: int = DATA_TYPE_64BIT,
    endian: str = "little",
    data_format: int = 1,
    dimension: int = 1,
    unit: str = "Second",
    axis_type: int | None = None,
    include_sweep: bool = True,
    title: str = "synthetic JEOL JDF 1D FID",
) -> bytes:
    """Build one deterministic JDF file with a single acquisition dimension."""
    if axis_type is None:
        axis_type = AXIS_COMPLEX if complex_axis else AXIS_REAL
    if unit == "Ppm":
        unit_base = UNIT_PPM
    elif unit == "Second":
        unit_base = UNIT_SECOND
    else:
        raise ValueError(f"unsupported fixture unit {unit!r}")

    order = "<" if endian == "little" else ">"
    entries = _parameters(
        points=points,
        sweep_hz=sweep_hz,
        nucleus=nucleus,
        order=order,
        include_sweep=include_sweep,
    )
    param_block = struct.pack(
        order + "4I", PARAM_ENTRY_SIZE, 0, len(entries) - 1, 64 * len(entries)
    )
    param_block += b"".join(entries)

    sections = 2 if axis_type in (AXIS_TPPI, AXIS_COMPLEX, 4) else 1
    code = "d" if data_type == DATA_TYPE_64BIT else "f"
    body = [fid_values(points, sweep_hz, imaginary=False)]
    if sections == 2:
        body.append(fid_values(points, sweep_hz, imaginary=True))
    data = b"".join(struct.pack(order + code, value) for part in body for value in part)

    param_start = HEADER_SIZE
    data_start = HEADER_SIZE + len(param_block)
    header = _header(
        endian=endian,
        points=points,
        sweep_hz=sweep_hz,
        data_type=data_type,
        data_format=data_format,
        dimension=dimension,
        axis_type=axis_type,
        unit_base=unit_base,
        param_start=param_start,
        param_length=len(param_block),
        data_start=data_start,
        data_length=len(data),
        title=title,
        include_axis_stop=include_sweep and unit == "Second",
    )
    return header + param_block + data


def generate_jeol_jdf(path: Path | str) -> None:
    """Write a deterministic 1D JEOL JDF fixture."""
    Path(path).write_bytes(build_jeol_jdf())
