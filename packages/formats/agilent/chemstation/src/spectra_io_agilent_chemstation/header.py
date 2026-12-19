"""Low-level header access for Agilent ChemStation files.

Strings are stored as one length byte followed by UTF-16LE code units, with no
separator between fields; each field lives at a fixed absolute offset. A field
whose length byte or payload falls outside the available bytes is treated as
absent, which keeps the detector safe on truncated heads.
"""

from __future__ import annotations

import struct

from spectra_io import FormatError

from .constants import MAX_STRING_CHARS


def _check(buf: bytes, offset: int, size: int) -> None:
    if offset < 0 or offset + size > len(buf):
        raise FormatError(
            f"truncated ChemStation header at 0x{offset:X}: need {size} bytes, "
            f"buffer has {len(buf)}",
            offset=offset,
        )


def read_string(buf: bytes, offset: int) -> str:
    """Read a length-prefixed UTF-16LE string, or ``""`` when invalid."""
    if offset < 0 or offset >= len(buf):
        return ""
    length = buf[offset]
    if not 1 <= length <= MAX_STRING_CHARS:
        return ""
    start = offset + 1
    end = start + 2 * length
    if end > len(buf):
        return ""
    return buf[start:end].decode("utf-16-le", errors="replace").rstrip("\x00")


def read_u16_be(buf: bytes, offset: int) -> int:
    _check(buf, offset, 2)
    return int.from_bytes(buf[offset : offset + 2], "big", signed=False)


def read_u16_le(buf: bytes, offset: int) -> int:
    _check(buf, offset, 2)
    return int.from_bytes(buf[offset : offset + 2], "little", signed=False)


def read_i16_be(buf: bytes, offset: int) -> int:
    _check(buf, offset, 2)
    return int.from_bytes(buf[offset : offset + 2], "big", signed=True)


def read_u32_be(buf: bytes, offset: int) -> int:
    _check(buf, offset, 4)
    return int.from_bytes(buf[offset : offset + 4], "big", signed=False)


def read_i32_be(buf: bytes, offset: int) -> int:
    _check(buf, offset, 4)
    return int.from_bytes(buf[offset : offset + 4], "big", signed=True)


def read_i32_le(buf: bytes, offset: int) -> int:
    _check(buf, offset, 4)
    return int.from_bytes(buf[offset : offset + 4], "little", signed=True)


def read_f32_be(buf: bytes, offset: int) -> float:
    _check(buf, offset, 4)
    return struct.unpack_from(">f", buf, offset)[0]


def read_f64_be(buf: bytes, offset: int) -> float:
    _check(buf, offset, 8)
    return struct.unpack_from(">d", buf, offset)[0]
