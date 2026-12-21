"""Read PerkinElmer .sp files (binary PEPE and ASCII PEDS variants)."""

from __future__ import annotations

import struct
from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

from .constants import (
    ABSCISSA_RANGE,
    ASCII_MARKER,
    ASCII_MARKER_WINDOW,
    BLOCK_DATASET,
    BLOCK_HEADER_SIZE,
    BLOCK_NAMES,
    BLOCK_START,
    DATA,
    DESCRIPTION_LENGTH,
    DESCRIPTION_OFFSET,
    FILE_TYPE,
    INTERVAL,
    MAGIC_ASCII,
    MAGIC_BINARY,
    NAME,
    NUM_POINTS,
    TYPE_CHAR,
    TYPE_COORD,
    TYPE_COORD_ARRAY,
    TYPE_COORD_RANGE,
    TYPE_DOUBLE,
    TYPE_ENUM,
    TYPE_INT,
    TYPE_LONG,
    TYPE_UINT,
    TYPE_ULONG,
    TYPE_USHORT,
    X_AXIS_LABEL,
    Y_AXIS_LABEL,
)


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head is one of the two .sp variants.

    The binary variant has a four byte magic. The ASCII variant only starts
    with ``PE ``, which is much too common to claim a file on its own, so the
    ``PEDS`` marker in the head must be present too.
    """
    if head[: len(MAGIC_BINARY)] == MAGIC_BINARY:
        return True
    return _is_ascii_variant(head)


def _is_ascii_variant(head: bytes) -> bool:
    return head[: len(MAGIC_ASCII)] == MAGIC_ASCII and ASCII_MARKER in head[:ASCII_MARKER_WINDOW]


def read_perkinelmer_sp(path: Path | str) -> Dataset:
    """Read a .sp file into a Dataset."""
    path = Path(path)
    raw = path.read_bytes()

    if raw[:4] == MAGIC_BINARY:
        return _read_binary(raw, source_path=str(path))
    if _is_ascii_variant(raw):
        return _read_ascii(raw, source_path=str(path))
    raise FormatError("not a PerkinElmer .sp file", format_name="perkinelmer-sp")


def _read_binary(raw: bytes, source_path: str | None) -> Dataset:
    """Walk the block tree of a binary .sp file."""
    description = raw[DESCRIPTION_OFFSET : DESCRIPTION_OFFSET + DESCRIPTION_LENGTH]
    metadata = Metadata()
    text = description.split(b"\x00")[0].decode("latin-1", errors="replace").strip()
    metadata["pe.description"] = text

    blocks = _read_blocks(raw, BLOCK_START, depth=0)
    datasets = [block for block in blocks if block["id"] == BLOCK_DATASET]
    if not datasets:
        raise FormatError("no data set block in the .sp file", format_name="perkinelmer-sp")

    members = _read_blocks(raw, datasets[0]["offset"], depth=1)
    values: dict[int, object] = {}
    for member in members:
        values[member["id"]] = _decode_payload(member["payload"])

    first_x, last_x = _as_pair(values.get(ABSCISSA_RANGE), 0.0, 0.0)
    step = values.get(INTERVAL)
    count = values.get(NUM_POINTS)
    count = int(count) if isinstance(count, (int, float)) else 0

    data = values.get(DATA)
    if not isinstance(data, np.ndarray) or data.size == 0:
        raise FormatError("no data array in the .sp file", format_name="perkinelmer-sp")
    y = data.astype(np.float64)
    if count and count <= y.size:
        y = y[:count]

    if isinstance(step, (int, float)) and step != 0:
        x = float(first_x) + float(step) * np.arange(y.size, dtype=np.float64)
    else:
        x = np.linspace(float(first_x), float(last_x), y.size)

    x_unit = values.get(X_AXIS_LABEL)
    y_unit = values.get(Y_AXIS_LABEL)
    if isinstance(x_unit, str):
        metadata["x.unit"] = x_unit
    if isinstance(y_unit, str):
        metadata["y.unit"] = y_unit
    name = values.get(NAME)
    if isinstance(name, str):
        metadata["file.original_name"] = name
    file_type = values.get(FILE_TYPE)
    if isinstance(file_type, str):
        metadata["pe.file_type"] = file_type
    metadata["pe.blocks"] = [BLOCK_NAMES.get(block["id"], block["id"]) for block in members]

    if y.size > 1 and x[0] > x[-1]:
        x = x[::-1].copy()
        y = y[::-1].copy()
        metadata["x.reversed"] = True

    provenance = Provenance(
        format_name="perkinelmer-sp",
        producer="PerkinElmer",
        source_path=source_path,
        notes=("PerkinElmer binary .sp",),
    )

    return Dataset(
        x=Axis(x, unit=x_unit if isinstance(x_unit, str) else None),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _read_ascii(raw: bytes, source_path: str | None) -> Dataset:
    """Parse the ASCII (PEDS) variant."""
    text = raw.decode("latin-1", errors="replace")
    lines = text.splitlines()

    metadata = Metadata()
    metadata["pe.variant"] = "ASCII (PEDS)"
    if len(lines) > 2:
        metadata["file.original_name"] = lines[2].strip()
    if len(lines) > 7:
        metadata["acq.analyst"] = lines[7].strip()

    grid_index = None
    data_index = None
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped == "#GR":
            grid_index = index
        elif stripped == "#DATA":
            data_index = index
            break

    if grid_index is None or data_index is None:
        raise FormatError(
            "the ASCII .sp file has no #GR or #DATA section",
            format_name="perkinelmer-sp",
        )

    def grid(offset: int) -> str:
        position = grid_index + offset
        if position < len(lines):
            return lines[position].strip()
        return ""

    x_unit = grid(1)
    y_unit = grid(2)
    first_x = _to_float(grid(5))
    step = _to_float(grid(6))
    count = int(_to_float(grid(7)))

    xs: list[float] = []
    ys: list[float] = []
    for line in lines[data_index + 1 :]:
        if not line.strip():
            continue
        parts = line.replace(",", "\t").split()
        if len(parts) < 2:
            continue
        xs.append(_to_float(parts[0]))
        ys.append(_to_float(parts[1]))

    x = np.asarray(xs, dtype=np.float64)
    y = np.asarray(ys, dtype=np.float64)
    if count and count <= y.size:
        x = x[:count]
        y = y[:count]
    if x.size and not np.any(x):
        x = first_x + step * np.arange(y.size, dtype=np.float64)

    if x_unit:
        metadata["x.unit"] = x_unit
    if y_unit:
        metadata["y.unit"] = y_unit

    if y.size > 1 and x[0] > x[-1]:
        x = x[::-1].copy()
        y = y[::-1].copy()
        metadata["x.reversed"] = True

    provenance = Provenance(
        format_name="perkinelmer-sp",
        producer="PerkinElmer",
        source_path=source_path,
        notes=("PerkinElmer ASCII .sp",),
    )

    return Dataset(
        x=Axis(x, unit=x_unit or None),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _read_blocks(raw: bytes, offset: int, depth: int) -> list[dict]:
    """Read the block sequence that starts at the given offset."""
    if depth > 8:
        return []
    blocks: list[dict] = []
    position = offset
    while position + BLOCK_HEADER_SIZE <= len(raw):
        block_id, length = struct.unpack_from("<Hi", raw, position)
        payload_start = position + BLOCK_HEADER_SIZE
        if length < 0 or payload_start + length > len(raw):
            break
        blocks.append(
            {
                "id": block_id,
                "offset": payload_start,
                "length": length,
                "payload": raw[payload_start : payload_start + length],
            }
        )
        position = payload_start + length
        if block_id == BLOCK_DATASET:
            blocks.extend(_read_blocks(raw, payload_start, depth + 1))
    return blocks


def _decode_payload(payload: bytes) -> object:
    """Decode a block payload according to its type code."""
    if len(payload) < 2:
        return None
    type_code = struct.unpack_from("<H", payload, 0)[0]
    body = payload[2:]
    if type_code == TYPE_CHAR:
        if len(body) < 2:
            return ""
        length = struct.unpack_from("<H", body, 0)[0]
        return body[2 : 2 + length].decode("latin-1", errors="replace")
    if type_code == TYPE_COORD_ARRAY:
        if len(body) < 4:
            return np.zeros(0)
        byte_length = struct.unpack_from("<I", body, 0)[0]
        count = byte_length // 8
        return np.frombuffer(body[4:], dtype="<f8", count=count)
    if type_code == TYPE_COORD_RANGE:
        if len(body) < 16:
            return (0.0, 0.0)
        return struct.unpack_from("<2d", body, 0)
    if type_code in (TYPE_COORD, TYPE_DOUBLE):
        if len(body) < 8:
            return 0.0
        return struct.unpack_from("<d", body, 0)[0]
    if type_code == TYPE_ENUM:
        if len(body) < 2:
            return 0
        return struct.unpack_from("<H", body, 0)[0]
    if type_code == TYPE_USHORT:
        if len(body) < 2:
            return 0
        return struct.unpack_from("<H", body, 0)[0]
    if type_code in (TYPE_UINT, TYPE_ULONG):
        if len(body) < 4:
            return 0
        return struct.unpack_from("<I", body, 0)[0]
    if type_code in (TYPE_LONG, TYPE_INT):
        if len(body) < 4:
            return 0
        return struct.unpack_from("<i", body, 0)[0]
    return None


def _as_pair(value: object, first: float, second: float) -> tuple[float, float]:
    """Return a two element tuple from a decoded payload."""
    if isinstance(value, tuple) and len(value) == 2:
        return float(value[0]), float(value[1])
    return first, second


def _to_float(text: str) -> float:
    try:
        return float(text.strip())
    except (TypeError, ValueError):
        return 0.0
