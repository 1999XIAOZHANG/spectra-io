"""Read Horiba LabSpec 6 ``.l6s`` single-spectrum containers.

A ``.l6s`` file is the same tagged LabSpec 6 container as ``.l6m``: a
``LabSpec6`` signature, a flags word at offset 0x0c, then labelled float32
payloads (``Spectr`` for the axis, ``Intens`` for the intensities). A single
spectrum is the whole payload, so exactly one intensity record is accepted.

Only uncompressed containers are decoded. A compressed container (flag 0x01)
or a byte-shuffled one (flag 0x04) is rejected with a named error instead of
being guessed.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from spectra_io import Dataset, FormatError, Metadata, Provenance

from .constants import (
    BINARY_WARNING,
    CONTEXT_AFTER,
    CONTEXT_BEFORE,
    COUNT_OFFSET,
    COUNT_TAG,
    DATA_OFFSET,
    DATA_TAG,
    FLAG_BYTE_SHUFFLE,
    FLAG_COMPRESSED,
    FLAGS_OFFSET,
    LABEL_INTENSITY,
    LABEL_SPECTRAL_AXIS,
    MAGIC,
    MAX_VALUES,
    PREFIX_BYTES,
    TYPE_TAG,
    UNIT_ALIASES,
    UNIT_TAG,
    UNIT_WINDOW,
)


@dataclass(frozen=True)
class _Block:
    """One tagged float32 payload found in the container."""

    label: str
    unit: str
    values: np.ndarray
    offset: int


def read_l6s(path: Path | str) -> Dataset:
    """Read a LabSpec 6 single-spectrum file into a Dataset."""
    path = Path(path)
    return parse_l6s(path.read_bytes(), source_path=str(path))


def parse_l6s(data: bytes, *, source_path: str | None = None) -> Dataset:
    """Parse the bytes of a LabSpec 6 single-spectrum file."""
    if not data.startswith(MAGIC):
        raise FormatError(
            "the file does not start with the LabSpec6 signature",
            offset=0,
            format_name="horiba-labspec",
        )
    _reject_compressed(data)

    axis_block = _spectral_axis(data)
    intensities = _intensity_block(data, axis_block.values.size)
    count = intensities.values.size // axis_block.values.size
    if count != 1:
        raise FormatError(
            f"a .l6s file holds one spectrum, the container holds {count}",
            offset=intensities.offset,
            format_name="horiba-labspec",
        )

    axis = axis_block.values
    values = intensities.values
    unit = _unit(axis_block.unit)
    if axis.size > 1 and axis[0] > axis[-1]:
        axis = axis[::-1].copy()
        values = values[::-1].copy()

    metadata = Metadata()
    metadata["labspec.container"] = "labspec6_binary"
    metadata["labspec.layout"] = "single_spectrum"
    metadata["labspec.spectrum_count"] = 1
    metadata["labspec.spectral_points"] = int(axis.size)
    metadata["labspec.axis_unit"] = unit
    metadata["labspec.axis_offset"] = axis_block.offset
    metadata["labspec.intensity_offset"] = intensities.offset
    metadata["labspec.warnings"] = [BINARY_WARNING]
    metadata["x.unit"] = unit
    metadata["y.unit"] = "counts"

    return Dataset.from_arrays(
        axis,
        values,
        unit=unit,
        label="axis",
        metadata=metadata,
        provenance=Provenance(
            format_name="horiba-labspec",
            producer="Horiba LabSpec 6",
            source_path=source_path,
            notes=("LabSpec6 single-spectrum container, experimental", BINARY_WARNING),
        ),
    )


def detect_l6s(head: bytes, suffix: str = "") -> bool:
    """True for a ``.l6s`` head with the LabSpec 6 signature.

    ``.l6m`` is deliberately excluded: maps stay with the ``horiba-l6m`` plugin
    even though both containers start with the same signature.
    """
    if suffix.lower() == ".l6m":
        return False
    if not head.startswith(MAGIC):
        return False
    return suffix.lower() == ".l6s"


def _reject_compressed(data: bytes) -> None:
    """Reject containers whose payload is not plain float32 blocks."""
    if len(data) < PREFIX_BYTES:
        return
    flags = struct.unpack_from("<I", data, FLAGS_OFFSET)[0]
    if flags & FLAG_COMPRESSED:
        raise FormatError(
            "the LabSpec6 container is compressed; only uncompressed .l6s files "
            "are supported",
            offset=FLAGS_OFFSET,
            format_name="horiba-labspec",
        )
    if flags & FLAG_BYTE_SHUFFLE:
        raise FormatError(
            "the LabSpec6 container is byte-shuffled; only plain .l6s payloads "
            "are supported",
            offset=FLAGS_OFFSET,
            format_name="horiba-labspec",
        )


def _spectral_axis(data: bytes) -> _Block:
    """The first strictly monotonic ``Spectr`` payload."""
    for block in _blocks(data, LABEL_SPECTRAL_AXIS):
        values = block.values
        if values.size < 2:
            continue
        if np.all(np.diff(values) > 0) or np.all(np.diff(values) < 0):
            return block
    raise FormatError(
        "the LabSpec6 container holds no monotonic Spectr axis",
        format_name="horiba-labspec",
    )


def _intensity_block(data: bytes, points: int) -> _Block:
    """The largest ``Intens`` payload that is a whole number of spectra."""
    candidates = [
        block
        for block in _blocks(data, LABEL_INTENSITY)
        if block.values.size >= points and block.values.size % points == 0
    ]
    if not candidates:
        raise FormatError(
            "the LabSpec6 container holds no Intens payload for the spectral axis",
            format_name="horiba-labspec",
        )
    return max(candidates, key=lambda block: block.values.size)


def _blocks(data: bytes, label: str) -> list[_Block]:
    """Every payload tagged with the given label."""
    found: list[_Block] = []
    pattern = TYPE_TAG + label.encode("ascii")
    for position in _find_all(data, pattern):
        label_pos = position + len(TYPE_TAG)
        terminator = label_pos + len(label)
        if terminator >= len(data) or data[terminator] != 0:
            continue
        unit = _unit_text(data, label_pos)
        window_start = max(0, label_pos - CONTEXT_BEFORE)
        window_end = min(len(data), label_pos + CONTEXT_AFTER)
        candidates: list[tuple[tuple[int, int], _Block]] = []
        for count_pos in _find_all(data, COUNT_TAG, window_start, window_end):
            count = _u32(data, count_pos + COUNT_OFFSET)
            if count is None or count == 0 or count > MAX_VALUES:
                continue
            data_pos = _find(data, DATA_TAG, count_pos + len(COUNT_TAG), count_pos + CONTEXT_AFTER)
            if data_pos is None:
                continue
            offset = data_pos + DATA_OFFSET
            values = _floats(data, offset, count)
            if values is None:
                continue
            # A count tag before the label belongs to an earlier block, so a tag
            # after the label always wins; ties are broken by distance.
            rank = (0 if count_pos >= label_pos else 1, abs(count_pos - label_pos))
            candidates.append(
                (rank, _Block(label=label, unit=unit, values=values, offset=offset))
            )
        if candidates:
            candidates.sort(key=lambda entry: entry[0])
            found.append(candidates[0][1])
    return found


def _unit_text(data: bytes, label_pos: int) -> str:
    """The unit string that follows the label, when the tag is close by."""
    position = _find(data, UNIT_TAG, label_pos, label_pos + UNIT_WINDOW)
    if position is None:
        return ""
    start = position + len(UNIT_TAG)
    end = data.find(b"\x00", start, start + 16)
    if end == -1:
        end = start + 16
    return data[start:end].decode("latin-1", errors="replace").strip()


def _unit(raw: str) -> str:
    lowered = raw.strip().lower()
    return UNIT_ALIASES.get(lowered, raw.strip() or "cm-1")


def _find(data: bytes, tag: bytes, start: int, end: int) -> int | None:
    start = max(0, start)
    end = min(len(data), max(start, end))
    position = data.find(tag, start, end)
    return None if position < 0 else position


def _find_all(data: bytes, tag: bytes, start: int = 0, end: int | None = None) -> list[int]:
    positions: list[int] = []
    cursor = max(0, start)
    limit = len(data) if end is None else min(len(data), end)
    while True:
        position = data.find(tag, cursor, limit)
        if position < 0:
            return positions
        positions.append(position)
        cursor = position + 1


def _u32(data: bytes, offset: int) -> int | None:
    if offset < 0 or offset + 4 > len(data):
        return None
    return struct.unpack_from("<I", data, offset)[0]


def _floats(data: bytes, offset: int, count: int) -> np.ndarray | None:
    end = offset + 4 * count
    if offset < 0 or end > len(data):
        return None
    values = np.frombuffer(data, dtype="<f4", count=count, offset=offset).astype(np.float64)
    if not np.all(np.isfinite(values)):
        return None
    return values


__all__ = ["detect_l6s", "parse_l6s", "read_l6s"]
