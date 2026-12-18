"""Deterministic ENVI cube and ERDAS LAN fixture generators."""

from __future__ import annotations

import struct
from pathlib import Path

import numpy as np

#: Data type code -> numpy type without a byte order prefix.
DATA_TYPES = {1: "u1", 2: "i2", 3: "i4", 4: "f4", 5: "f8", 12: "u2"}

INTERLEAVES = ("bsq", "bil", "bip")

HEADER_MAGIC = "ENVI"
LAN_MAGIC = b"HEAD74"
LAN_HEADER_SIZE = 128
LAN_DTYPE = "<u2"


def cube_values(*, samples: int = 16, lines: int = 12, bands: int = 8) -> np.ndarray:
    """A small integer cube whose values fit every supported storage type."""
    rows = np.arange(lines, dtype=np.int64)[:, None, None]
    cols = np.arange(samples, dtype=np.int64)[None, :, None]
    band = np.arange(bands, dtype=np.int64)[None, None, :]
    return (rows * 13 + cols * 7 + band * 3) % 251


def build_cube(
    *,
    samples: int = 16,
    lines: int = 12,
    bands: int = 8,
    data_type: int = 4,
    interleave: str = "bsq",
    byte_order: int = 0,
    header_offset: int = 0,
    wavelengths: list[float] | None = None,
) -> tuple[bytes, str]:
    """Build one cube payload and its ENVI header.

    ``wavelengths`` defaults to a 10 nm ramp starting at 400 nm. Pass an empty
    list to omit the ``wavelength`` key.
    """
    if data_type not in DATA_TYPES:
        raise ValueError(f"unsupported data type {data_type}")
    if interleave not in INTERLEAVES:
        raise ValueError(f"unsupported interleave {interleave}")
    dtype = DATA_TYPES[data_type]
    dtype = (">" if byte_order else "<") + dtype

    values = cube_values(samples=samples, lines=lines, bands=bands)
    if interleave == "bsq":
        stored = values.transpose(2, 0, 1)
    elif interleave == "bil":
        stored = values.transpose(0, 2, 1)
    else:
        stored = values
    payload = b"\x00" * header_offset + stored.astype(dtype).tobytes(order="C")

    if wavelengths is None:
        wavelengths = [400.0 + 10.0 * index for index in range(bands)]
    header = build_header(
        samples=samples,
        lines=lines,
        bands=bands,
        data_type=data_type,
        interleave=interleave,
        byte_order=byte_order,
        header_offset=header_offset,
        wavelengths=wavelengths,
    )
    return payload, header


def build_header(
    *,
    samples: int = 16,
    lines: int = 12,
    bands: int = 8,
    data_type: int = 4,
    interleave: str = "bsq",
    byte_order: int = 0,
    header_offset: int = 0,
    wavelengths: list[float] | None = None,
) -> str:
    """Build the plain-text ENVI header that describes the cube."""
    if wavelengths is None:
        wavelengths = [400.0 + 10.0 * index for index in range(bands)]
    lines_out = [
        HEADER_MAGIC,
        f"samples = {samples}",
        f"lines = {lines}",
        f"bands = {bands}",
        f"header offset = {header_offset}",
        "file type = ENVI Standard",
        f"data type = {data_type}",
        f"interleave = {interleave}",
        f"byte order = {byte_order}",
        "wavelength units = nm",
    ]
    if wavelengths:
        values = ", ".join(f"{value:.4f}" for value in wavelengths)
        lines_out.append(f"wavelength = {{{values}}}")
    return "\n".join(lines_out) + "\n"


def generate_envi_cube(path: Path | str) -> None:
    """Write a deterministic ENVI cube and its sibling header."""
    path = Path(path)
    payload, header = build_cube()
    path.write_bytes(payload)
    path.with_suffix(".hdr").write_text(header, encoding="utf-8", newline="\n")


def lan_values(*, rows: int = 145, cols: int = 145, bands: int = 220) -> np.ndarray:
    """A deterministic uint16 cube in (row, col, band) order."""
    row = np.arange(rows, dtype=np.int64)[:, None, None]
    col = np.arange(cols, dtype=np.int64)[None, :, None]
    band = np.arange(bands, dtype=np.int64)[None, None, :]
    return (row * 3 + col * 5 + band * 7) % 60000


def build_lan(*, rows: int = 145, cols: int = 145, bands: int = 220) -> bytes:
    """Build an ERDAS LAN image: 128 byte HEAD74 header plus uint16 BIL data."""
    header = bytearray(LAN_HEADER_SIZE)
    header[: len(LAN_MAGIC)] = LAN_MAGIC
    struct.pack_into("<I", header, 8, bands)
    struct.pack_into("<I", header, 16, rows)
    struct.pack_into("<I", header, 20, cols)

    values = lan_values(rows=rows, cols=cols, bands=bands)
    # BIL on disk is (row, band, col).
    payload = values.transpose(0, 2, 1).astype(LAN_DTYPE).tobytes(order="C")
    return bytes(header) + payload


def generate_erdas_lan(path: Path | str) -> None:
    """Write a deterministic ERDAS LAN image."""
    Path(path).write_bytes(build_lan())
