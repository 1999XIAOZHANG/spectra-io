"""Read Horiba LabSpec 6 ``.l6m`` binary maps.

The container starts with the ASCII signature ``LabSpec6`` and stores every
payload in a tagged block: a type tag naming the payload (``Spectr`` for the
spectral axis, ``Intens`` for the intensity matrix, ``X``/``Y`` for the map
axes), a unit tag and a count tag followed by little endian float32 values.

Only one observed map layout is decoded; every read carries the
``horiba_labspec6_binary_experimental`` warning.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from spectra_io import ROLE_SAMPLE, Axis, Dataset, FormatError, Metadata, Provenance, Signal

from .constants import (
    CONTEXT_AFTER,
    CONTEXT_BEFORE,
    COUNT_OFFSET,
    COUNT_TAG,
    DATA_OFFSET,
    DATA_TAG,
    EXPERIMENTAL_WARNING,
    EXTENSIONS,
    LABEL_INTENSITY,
    LABEL_SPATIAL_X,
    LABEL_SPATIAL_Y,
    LABEL_SPECTRAL_AXIS,
    MAGIC,
    MAX_SPATIAL_POINTS,
    MAX_VALUES,
    TYPE_TAG,
    UNIT_ALIASES,
    UNIT_TAG,
    UNIT_WINDOW,
)


@dataclass(frozen=True)
class Block:
    """One tagged float32 payload found in the container."""

    label: str
    unit: str
    values: np.ndarray
    offset: int


def read_l6m(path: Path | str) -> Dataset:
    """Read a LabSpec 6 binary map into a Dataset."""
    path = Path(path)
    data = path.read_bytes()
    if not data.startswith(MAGIC[0]):
        raise FormatError(
            "the file does not start with the LabSpec6 signature",
            offset=0,
            format_name="horiba-l6m",
        )

    axis_block = _spectral_axis(data)
    spectral = axis_block.values
    intensities = _intensity_matrix(data, spectral.size)
    count = intensities.values.size // spectral.size
    matrix = intensities.values.reshape(count, spectral.size).T

    unit = _unit(axis_block.unit)
    metadata = Metadata()
    metadata["horiba_l6m.container"] = "labspec6_binary"
    metadata["horiba_l6m.spectrum_count"] = count
    metadata["horiba_l6m.spectral_points"] = int(spectral.size)
    metadata["horiba_l6m.axis_unit"] = unit
    metadata["horiba_l6m.intensity_offset"] = intensities.offset
    metadata["horiba_l6m.axis_offset"] = axis_block.offset
    metadata["horiba_l6m.warnings"] = [EXPERIMENTAL_WARNING]
    metadata["x.unit"] = unit
    metadata["y.unit"] = "counts"

    spatial = _spatial_pair(data, count)
    coords = {"x": Axis(spectral, unit=unit, label="raman shift")}
    if spatial is not None:
        x_values, y_values, spatial_unit = spatial
        metadata["horiba_l6m.spatial_unit"] = spatial_unit
        metadata["horiba_l6m.spatial_x"] = [float(value) for value in x_values]
        metadata["horiba_l6m.spatial_y"] = [float(value) for value in y_values]
        metadata["horiba_l6m.spatial_axis_order"] = "x_slowest_y_fastest"
        if count > 1:
            coords["point"] = Axis(np.arange(count, dtype=np.float64), label="map point")

    if count == 1:
        signal = Signal(
            values=matrix[:, 0],
            dims=("x",),
            coords={"x": coords["x"]},
            role=ROLE_SAMPLE,
            name="intensity",
        )
    else:
        signal = Signal(
            values=matrix,
            dims=("x", "point"),
            coords=coords,
            role=ROLE_SAMPLE,
            name="intensity",
        )

    return Dataset.from_signals(
        [signal],
        metadata=metadata,
        provenance=Provenance(
            format_name="horiba-l6m",
            producer="Horiba LabSpec 6",
            source_path=str(path),
            notes=("LabSpec6 binary map, experimental", EXPERIMENTAL_WARNING),
        ),
    )


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head starts with the LabSpec6 signature."""
    if suffix.lower() not in EXTENSIONS:
        return False
    return head.startswith(MAGIC[0])


def _spectral_axis(data: bytes) -> Block:
    """The first monotonic ``Spectr`` payload."""
    for block in _blocks(data, LABEL_SPECTRAL_AXIS):
        values = block.values
        if values.size < 2:
            continue
        if np.all(np.diff(values) > 0) or np.all(np.diff(values) < 0):
            return block
    raise FormatError(
        "the LabSpec6 container holds no monotonic Spectr axis",
        format_name="horiba-l6m",
    )


def _intensity_matrix(data: bytes, points: int) -> Block:
    """The largest ``Intens`` payload that is a whole number of spectra."""
    candidates = [
        block
        for block in _blocks(data, LABEL_INTENSITY)
        if block.values.size >= points and block.values.size % points == 0
    ]
    if not candidates:
        raise FormatError(
            "the LabSpec6 container holds no Intens matrix for the spectral axis",
            format_name="horiba-l6m",
        )
    return max(candidates, key=lambda block: block.values.size)


def _spatial_pair(data: bytes, count: int) -> tuple[np.ndarray, np.ndarray, str] | None:
    """The X/Y map axes that multiply to the spectrum count."""
    x_blocks = _usable_axes(_blocks(data, LABEL_SPATIAL_X), count)
    y_blocks = _usable_axes(_blocks(data, LABEL_SPATIAL_Y), count)
    for x_block in x_blocks:
        for y_block in y_blocks:
            if x_block.values.size * y_block.values.size != count:
                continue
            unit = x_block.unit or y_block.unit
            return x_block.values, y_block.values, _unit(unit)
    return None


def _usable_axes(blocks: list[Block], count: int) -> list[Block]:
    return [block for block in blocks if 2 <= block.values.size <= min(count, MAX_SPATIAL_POINTS)]


def _blocks(data: bytes, label: str) -> list[Block]:
    """Every payload tagged with the given label."""
    found: list[Block] = []
    pattern = TYPE_TAG + label.encode("ascii")
    for position in _find_all(data, pattern, 0, len(data)):
        label_pos = position + len(TYPE_TAG)
        terminator = label_pos + len(label)
        if terminator >= len(data) or data[terminator] != 0:
            continue
        unit = _unit_text(data, label_pos)
        window_start = max(0, label_pos - CONTEXT_BEFORE)
        window_end = min(len(data), label_pos + CONTEXT_AFTER)
        candidates: list[tuple[tuple[int, int], Block]] = []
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
            # A count tag before the label belongs to an earlier block, so a
            # tag after the label always wins; ties are broken by distance.
            rank = (0 if count_pos >= label_pos else 1, abs(count_pos - label_pos))
            candidates.append((rank, Block(label=label, unit=unit, values=values, offset=offset)))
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


def _find_all(data: bytes, tag: bytes, start: int, end: int) -> list[int]:
    positions: list[int] = []
    cursor = max(0, start)
    limit = min(len(data), end)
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


__all__ = ["EXTENSIONS", "MAGIC", "detect", "read_l6m"]
