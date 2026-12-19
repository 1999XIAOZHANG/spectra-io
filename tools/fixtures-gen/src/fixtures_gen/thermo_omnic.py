"""Deterministic Thermo Fisher OMNIC fixture generators (.spa, .spg, .srs)."""

from __future__ import annotations

import math
import struct
from pathlib import Path

SIGNATURE_SPA = b"Spectral Data File\r\n"
SIGNATURE_SRS = b"Spectral Exte File\r\n"

NAME_OFFSET = 30
NAME_LENGTH = 256
KEY_COUNT_OFFSET = 294
TIMESTAMP_OFFSET = 296
DIRECTORY_OFFSET = 304
ENTRY_SIZE = 16

HEADER_HISTORY_OFFSET = 208
HISTORY_LENGTH = 64

KEY_HEADER = 2
KEY_INTENSITIES = 3
KEY_HISTORY = 27
KEY_SAMPLE_INTERFEROGRAM = 102
KEY_BACKGROUND_INTERFEROGRAM = 103
KEY_SPECTRUM_TITLE = 107

SERIES_ANCHOR = bytes.fromhex("02000000180000000000")
ANCHOR_TO_HEADER = -152
ANCHOR_TO_DATA = -60
SPECTRUM_TAG_SIZE = 84
SPECTRUM_GAP = 16


def _entry(key: int, position: int, length: int) -> bytes:
    """One 16 byte directory entry."""
    return struct.pack("<BBI I", key, 0, position, length).ljust(ENTRY_SIZE, b"\x00")


def _spectral_header(
    *,
    n_points: int,
    first: float,
    last: float,
    x_unit_code: int,
    data_unit_code: int,
    size: int = 512,
) -> bytes:
    """Build a spectral header block."""
    header = bytearray(size)
    struct.pack_into("<I", header, 4, n_points)
    header[8] = x_unit_code
    header[12] = data_unit_code
    struct.pack_into("<f", header, 16, first)
    struct.pack_into("<f", header, 20, last)
    struct.pack_into("<I", header, 28, n_points)
    struct.pack_into("<I", header, 36, 16)
    struct.pack_into("<I", header, 68, 600)
    struct.pack_into("<f", header, 80, 9400.0)
    struct.pack_into("<f", header, 188, 5.0)
    history = b"synthetic OMNIC fixture\x00"
    header[HEADER_HISTORY_OFFSET : HEADER_HISTORY_OFFSET + len(history)] = history
    return bytes(header)


def _values(n_points: int, first: float, last: float, scale: float = 1.0) -> list[float]:
    """A deterministic two peak spectrum."""
    values = []
    for point in range(n_points):
        x = first + (last - first) * point / (n_points - 1)
        peak = math.exp(-(((x - 1600.0) / 150.0) ** 2))
        values.append(round(peak * scale, 8))
    return values


def build_spa(
    *,
    n_points: int = 256,
    first: float = 4000.0,
    last: float = 400.0,
    x_unit_code: int = 1,
    data_unit_code: int = 17,
    name: str = "synthetic.spa",
    timestamp: int = 450000000,
    interferogram_points: int | None = None,
) -> bytes:
    """Build a minimal but valid OMNIC .spa file.

    When ``interferogram_points`` is set, the file also carries the sample and
    background interferograms (directory keys 102 and 103), which the reader
    exposes as extra signals.
    """
    header = _spectral_header(
        n_points=n_points,
        first=first,
        last=last,
        x_unit_code=x_unit_code,
        data_unit_code=data_unit_code,
    )
    data = struct.pack(f"<{n_points}f", *_values(n_points, first, last))
    history = b"synthetic OMNIC history\x00"

    blocks: list[tuple[int, bytes]] = [
        (KEY_HEADER, header),
        (KEY_INTENSITIES, data),
        (KEY_HISTORY, history),
    ]
    if interferogram_points is not None:
        step = 6.0 * math.pi / max(1, interferogram_points - 1)
        sample = [math.sin(index * step) * 100.0 for index in range(interferogram_points)]
        background = [value * 2.0 for value in sample]
        blocks.append(
            (
                KEY_SAMPLE_INTERFEROGRAM,
                struct.pack(f"<{interferogram_points}f", *sample),
            )
        )
        blocks.append(
            (
                KEY_BACKGROUND_INTERFEROGRAM,
                struct.pack(f"<{interferogram_points}f", *background),
            )
        )

    entries = [(key, len(payload)) for key, payload in blocks]
    directory_size = (len(entries) + 1) * ENTRY_SIZE
    directory_entries: list[bytes] = []
    position = DIRECTORY_OFFSET + directory_size
    for key, payload in blocks:
        length = 0 if key == KEY_HEADER else len(payload)
        directory_entries.append(_entry(key, position, length))
        position += len(payload)
    directory_entries.append(_entry(0, 0, 0))
    directory = b"".join(directory_entries)

    out = bytearray(DIRECTORY_OFFSET + directory_size)
    out[0 : len(SIGNATURE_SPA)] = SIGNATURE_SPA
    name_bytes = name.encode("latin-1")[: NAME_LENGTH - 1] + b"\x00"
    out[NAME_OFFSET : NAME_OFFSET + len(name_bytes)] = name_bytes
    struct.pack_into("<H", out, KEY_COUNT_OFFSET, len(entries))
    struct.pack_into("<I", out, TIMESTAMP_OFFSET, timestamp)
    out[DIRECTORY_OFFSET : DIRECTORY_OFFSET + directory_size] = directory

    for _, payload in blocks:
        out += payload
    return bytes(out)


def build_spg(
    *,
    n_spectra: int = 3,
    n_points: int = 128,
    first: float = 4000.0,
    last: float = 400.0,
    x_unit_code: int = 1,
    data_unit_code: int = 17,
    name: str = "synthetic.spg",
) -> bytes:
    """Build an OMNIC .spg file holding several spectra."""
    entries: list[tuple[int, int, int]] = []
    header_size = 512
    data_size = 4 * n_points
    title_size = 260

    payload = bytearray()
    for index in range(n_spectra):
        header = _spectral_header(
            n_points=n_points,
            first=first,
            last=last,
            x_unit_code=x_unit_code,
            data_unit_code=data_unit_code,
            size=header_size,
        )
        title = bytearray(title_size)
        label = f"spectrum {index}".encode("latin-1")
        title[0 : len(label)] = label
        struct.pack_into("<I", title, 256, 450000000 + index * 60)
        data = struct.pack(f"<{n_points}f", *_values(n_points, first, last, 1.0 + 0.1 * index))

        header_position = len(payload)
        title_position = header_position + len(header)
        data_position = title_position + len(title)
        entries.append((KEY_HEADER, header_position, 0))
        entries.append((KEY_SPECTRUM_TITLE, title_position, title_size))
        entries.append((KEY_INTENSITIES, data_position, data_size))
        payload += header
        payload += title
        payload += data

    directory_size = (len(entries) + 1) * ENTRY_SIZE
    base = DIRECTORY_OFFSET + directory_size
    directory = b"".join(
        [_entry(key, base + position, length) for key, position, length in entries]
        + [_entry(0, 0, 0)]
    )

    out = bytearray(base)
    out[0 : len(SIGNATURE_SPA)] = SIGNATURE_SPA
    name_bytes = name.encode("latin-1")[: NAME_LENGTH - 1] + b"\x00"
    out[NAME_OFFSET : NAME_OFFSET + len(name_bytes)] = name_bytes
    struct.pack_into("<H", out, KEY_COUNT_OFFSET, len(entries))
    struct.pack_into("<I", out, TIMESTAMP_OFFSET, 450000000)
    out[DIRECTORY_OFFSET : DIRECTORY_OFFSET + directory_size] = directory
    out += payload
    return bytes(out)


def build_srs(
    *,
    n_spectra: int = 3,
    n_points: int = 128,
    first: float = 4000.0,
    last: float = 400.0,
    x_unit_code: int = 1,
    data_unit_code: int = 17,
    minutes: float = 2.5,
) -> bytes:
    """Build an OMNIC .srs time series file."""
    header_size = 2048
    header = bytearray(header_size)
    struct.pack_into("<I", header, 4, n_points)
    header[8] = x_unit_code
    header[12] = data_unit_code
    struct.pack_into("<f", header, 16, first)
    struct.pack_into("<f", header, 20, last)
    struct.pack_into("<I", header, 28, n_points)
    struct.pack_into("<I", header, 36, 16)
    struct.pack_into("<f", header, 80, 9400.0)
    struct.pack_into("<f", header, 188, 5.0)
    name = "synthetic series".encode("utf-16-le")
    header[938 : 938 + len(name)] = name
    struct.pack_into("<f", header, 1002, minutes)
    struct.pack_into("<f", header, 1006, minutes)
    struct.pack_into("<f", header, 1010, 0.0)
    struct.pack_into("<I", header, 1026, n_spectra)
    history = b"synthetic OMNIC series\x00"
    header[1200 : 1200 + len(history)] = history

    header_position = 512
    background_position = header_position + header_size + 240
    data_position = background_position + 300

    out = bytearray(data_position)
    out[0 : len(SIGNATURE_SRS)] = SIGNATURE_SRS
    out[header_position : header_position + header_size] = header

    anchor1 = header_position - ANCHOR_TO_HEADER
    anchor2 = background_position - ANCHOR_TO_HEADER
    anchor3 = data_position - ANCHOR_TO_DATA
    out[anchor1 : anchor1 + len(SERIES_ANCHOR)] = SERIES_ANCHOR
    out[anchor2 : anchor2 + len(SERIES_ANCHOR)] = SERIES_ANCHOR
    out[anchor3 : anchor3 + len(SERIES_ANCHOR)] = SERIES_ANCHOR

    records = bytearray()
    for index in range(n_spectra):
        if index > 0:
            records += b"\x00" * SPECTRUM_GAP
        tag = (f"spectrum {index}").encode("latin-1")
        records += tag.ljust(SPECTRUM_TAG_SIZE, b"\x00")
        records += struct.pack(f"<{n_points}f", *_values(n_points, first, last, 1.0 + 0.1 * index))
    out += records

    result = bytes(out)
    assert result.count(SERIES_ANCHOR) == 3, "the fixture must contain exactly three anchors"
    return result


def build_srsx(
    *,
    n_spectra: int = 3,
    n_points: int = 128,
    first: float = 4000.0,
    last: float = 400.0,
    x_unit_code: int = 1,
    data_unit_code: int = 17,
    minutes: float = 2.5,
) -> bytes:
    """Build a ``.srsx`` sample.

    No distinct ``.srsx`` signature is documented, so the fixture carries the
    ``Spectral Exte File`` signature and the ``.srs`` payload the reader accepts.
    """
    return build_srs(
        n_spectra=n_spectra,
        n_points=n_points,
        first=first,
        last=last,
        x_unit_code=x_unit_code,
        data_unit_code=data_unit_code,
        minutes=minutes,
    )


def generate_thermo_omnic(path: Path | str) -> None:
    """Write a deterministic OMNIC fixture."""
    Path(path).write_bytes(build_spa())
