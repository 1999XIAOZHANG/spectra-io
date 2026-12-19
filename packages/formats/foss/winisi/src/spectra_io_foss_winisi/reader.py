"""Read FOSS WinISI / ISIscan native ``.nir`` and ``.cal`` files.

The container is a fixed 0x380 byte header followed by one block per sample.
Each block holds a 256 byte sample header, the absorbance spectrum as float32,
zero padding to a multiple of 128 bytes and 32 float32 constituent values.
The wavelength axis is rebuilt from the per-segment start/step table.
"""

from __future__ import annotations

import math
import struct
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from spectra_io import Dataset, FormatError, Metadata, Provenance

from .constants import (
    CONSTITUENT_BYTES,
    CONSTITUENT_MISSING_SENTINEL,
    CONSTITUENT_SLOTS,
    DS_SERIES_MODEL_PREFIX,
    EXTENSIONS,
    FILE_TYPES,
    HEADER_BYTES,
    INSTRUMENT_TYPES,
    LENGTH_CONSTITUENT_NAME,
    LENGTH_FILE_ID,
    LENGTH_INSTRUMENT_SERIAL,
    LENGTH_MASTER_SERIAL,
    LENGTH_MODEL,
    LENGTH_OPERATOR,
    LENGTH_SAMPLE_NUMBER,
    MATH_TERMS,
    MAX_SEGMENT_VALUES,
    MAX_SEGMENTS,
    MOISTURE_BASIS,
    OFFSET_CONSTITUENT_NAMES,
    OFFSET_CONSTITUENTS,
    OFFSET_DELETED_SAMPLES,
    OFFSET_FILE_ID,
    OFFSET_FILE_TYPE,
    OFFSET_INSTRUMENT_SERIAL,
    OFFSET_INSTRUMENT_TYPE,
    OFFSET_LIVE_SAMPLES,
    OFFSET_MASTER_SERIAL,
    OFFSET_MATH_TREATMENT,
    OFFSET_MODEL,
    OFFSET_MOISTURE_BASIS,
    OFFSET_POINTS,
    OFFSET_SEGMENT_ENDS,
    OFFSET_SEGMENT_POINTS,
    OFFSET_SEGMENT_STARTS,
    OFFSET_SEGMENT_STEPS,
    OFFSET_SEGMENTS,
    OFFSET_SPACING_MODE,
    SAMPLE_HEADER_BYTES,
    SAMPLE_OFFSET_DELETED,
    SAMPLE_OFFSET_NUMBER,
    SAMPLE_OFFSET_OPERATOR,
    SAMPLE_OFFSET_PRODUCT_CODE,
    SAMPLE_OFFSET_SEQUENCE,
    SAMPLE_OFFSET_UNIX_TIME,
    SIGNATURE_MARKERS,
    SPECTRUM_ALIGNMENT,
    TRAILER_ENTRY_BYTES,
)

#: How many characters of an ASCII field are kept before the first NUL.
_ASCII = "latin-1"


def read_winisi(path: Path | str) -> Dataset:
    """Read a WinISI / ISIscan native file into a Dataset."""
    path = Path(path)
    data = path.read_bytes()
    if len(data) < HEADER_BYTES:
        raise FormatError(
            f"the WinISI file is shorter than its {HEADER_BYTES} byte header",
            offset=len(data),
            format_name="foss-winisi",
        )

    file_type = _u16(data, OFFSET_FILE_TYPE)
    if file_type not in FILE_TYPES:
        raise FormatError(
            f"unknown WinISI file kind {file_type}",
            offset=OFFSET_FILE_TYPE,
            format_name="foss-winisi",
        )
    points = _u16(data, OFFSET_POINTS)
    constituents = _u16(data, OFFSET_CONSTITUENTS)
    if points == 0:
        raise FormatError(
            "the WinISI header declares zero points",
            offset=OFFSET_POINTS,
            format_name="foss-winisi",
        )
    if constituents > CONSTITUENT_SLOTS:
        raise FormatError(
            f"the WinISI header declares {constituents} constituents, "
            f"at most {CONSTITUENT_SLOTS} fit the layout",
            offset=OFFSET_CONSTITUENTS,
            format_name="foss-winisi",
        )

    segments = _u16(data, OFFSET_SEGMENTS)
    segment_points = struct.unpack_from(f"<{MAX_SEGMENTS}H", data, OFFSET_SEGMENT_POINTS)
    starts = struct.unpack_from(f"<{MAX_SEGMENT_VALUES}f", data, OFFSET_SEGMENT_STARTS)
    steps = struct.unpack_from(f"<{MAX_SEGMENT_VALUES}f", data, OFFSET_SEGMENT_STEPS)
    ends = struct.unpack_from(f"<{MAX_SEGMENT_VALUES}f", data, OFFSET_SEGMENT_ENDS)
    axis = _build_axis(points, segments, segment_points, starts, steps)

    names = _constituent_names(data)
    padding = _aligned(points * 4)
    record_bytes = SAMPLE_HEADER_BYTES + padding + CONSTITUENT_SLOTS * CONSTITUENT_BYTES
    blocks, has_trailer, tail = _block_count(data, record_bytes)

    spectra: list[np.ndarray] = []
    sample_numbers: list[str] = []
    sequences: list[int] = []
    product_codes: list[int] = []
    operators: list[str] = []
    acquired: list[int] = []
    targets: list[dict[str, float | None]] = []
    deleted = 0

    for index in range(blocks):
        start = HEADER_BYTES + index * record_bytes
        if data[start + SAMPLE_OFFSET_DELETED] != 0:
            deleted += 1
            continue
        spectrum = np.frombuffer(
            data,
            dtype="<f4",
            count=points,
            offset=start + SAMPLE_HEADER_BYTES,
        ).astype(np.float64)
        if not np.all(np.isfinite(spectrum)):
            raise FormatError(
                f"sample block {index} holds a non-finite value",
                offset=start + SAMPLE_HEADER_BYTES,
                format_name="foss-winisi",
            )
        values = np.frombuffer(
            data,
            dtype="<f4",
            count=CONSTITUENT_SLOTS,
            offset=start + SAMPLE_HEADER_BYTES + padding,
        ).astype(np.float64)
        spectra.append(spectrum)
        sample_numbers.append(_text(data, start + SAMPLE_OFFSET_NUMBER, LENGTH_SAMPLE_NUMBER))
        sequences.append(_u16(data, start + SAMPLE_OFFSET_SEQUENCE))
        product_codes.append(_u16(data, start + SAMPLE_OFFSET_PRODUCT_CODE))
        operators.append(_text(data, start + SAMPLE_OFFSET_OPERATOR, LENGTH_OPERATOR))
        acquired.append(struct.unpack_from("<I", data, start + SAMPLE_OFFSET_UNIX_TIME)[0])
        targets.append(_targets(names, values, constituents))

    if not spectra:
        raise FormatError(
            "the WinISI file holds no live sample block",
            format_name="foss-winisi",
        )

    matrix = np.column_stack(spectra)
    y = matrix[:, 0] if matrix.shape[1] == 1 else matrix

    metadata = Metadata()
    metadata["foss_winisi.file_kind"] = FILE_TYPES[file_type]
    metadata["foss_winisi.version_word"] = file_type
    metadata["foss_winisi.points"] = points
    metadata["foss_winisi.declared_constituents"] = constituents
    metadata["foss_winisi.live_samples"] = _u16(data, OFFSET_LIVE_SAMPLES)
    metadata["foss_winisi.deleted_samples"] = _u16(data, OFFSET_DELETED_SAMPLES)
    metadata["foss_winisi.skipped_deleted_blocks"] = deleted
    metadata["foss_winisi.file_id"] = _text(data, OFFSET_FILE_ID, LENGTH_FILE_ID)
    metadata["foss_winisi.master_serial"] = _text(data, OFFSET_MASTER_SERIAL, LENGTH_MASTER_SERIAL)
    metadata["foss_winisi.instrument_serial"] = _text(
        data, OFFSET_INSTRUMENT_SERIAL, LENGTH_INSTRUMENT_SERIAL
    )
    metadata["foss_winisi.model"] = _text(data, OFFSET_MODEL, LENGTH_MODEL)
    instrument = _u16(data, OFFSET_INSTRUMENT_TYPE)
    metadata["foss_winisi.instrument_type"] = INSTRUMENT_TYPES.get(instrument, str(instrument))
    metadata["foss_winisi.moisture_basis"] = MOISTURE_BASIS.get(
        _u16(data, OFFSET_MOISTURE_BASIS), "unknown"
    )
    metadata["foss_winisi.math_treatment"] = list(
        struct.unpack_from(f"<{MATH_TERMS}H", data, OFFSET_MATH_TREATMENT)
    )
    metadata["foss_winisi.spacing_mode"] = _u16(data, OFFSET_SPACING_MODE)
    metadata["foss_winisi.segments"] = segments
    metadata["foss_winisi.segment_points"] = list(segment_points[: min(segments, MAX_SEGMENTS)])
    metadata["foss_winisi.segment_starts"] = [round(float(value), 6) for value in starts]
    metadata["foss_winisi.segment_steps"] = [round(float(value), 6) for value in steps]
    metadata["foss_winisi.segment_ends"] = [round(float(value), 6) for value in ends]
    metadata["foss_winisi.constituents"] = names[:constituents]
    metadata["foss_winisi.targets"] = targets
    metadata["foss_winisi.sample_numbers"] = sample_numbers
    metadata["foss_winisi.sequences"] = sequences
    metadata["foss_winisi.product_codes"] = product_codes
    metadata["foss_winisi.operators"] = operators
    metadata["foss_winisi.acquired_unix_time"] = acquired
    metadata["foss_winisi.acquired_utc"] = [_utc(value) for value in acquired]
    metadata["foss_winisi.has_trailer_index"] = has_trailer
    metadata["foss_winisi.layout"] = (
        "degraded" if tail else ("indexed" if has_trailer else "unindexed")
    )
    metadata["foss_winisi.record_bytes"] = record_bytes
    if tail:
        metadata["foss_winisi.unaligned_tail_bytes"] = tail
    metadata["x.unit"] = "nm"
    metadata["y.unit"] = "AU"

    return Dataset.from_arrays(
        axis,
        y,
        unit="nm",
        label="wavelength",
        metadata=metadata,
        provenance=Provenance(
            format_name="foss-winisi",
            producer="FOSS WinISI / ISIscan",
            source_path=str(path),
            notes=("WinISI native container, reverse engineered blocks",),
        ),
    )


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like a native WinISI / ISIscan container.

    The format is routed by header signature, never by extension alone: the
    ``.nir`` suffix is shared with BUCHI NIRCal, whose header starts with text.
    """
    if len(head) < HEADER_BYTES:
        return False
    if _u16(head, OFFSET_FILE_TYPE) not in FILE_TYPES:
        return False
    points = _u16(head, OFFSET_POINTS)
    if not 0 < points <= 20_000:
        return False
    if _u16(head, OFFSET_CONSTITUENTS) > CONSTITUENT_SLOTS:
        return False
    upper = head[:HEADER_BYTES].upper()
    if any(marker in upper for marker in SIGNATURE_MARKERS):
        return True
    if head[OFFSET_MODEL : OFFSET_MODEL + len(DS_SERIES_MODEL_PREFIX)].startswith(
        DS_SERIES_MODEL_PREFIX
    ):
        return True
    # Spectra of instruments WinISI does not name are accepted only when the
    # whole header is consistent and the suffix belongs to this container.
    return (
        suffix.lower() in EXTENSIONS
        and 1 <= _u16(head, OFFSET_SEGMENTS) <= MAX_SEGMENT_VALUES
        and _u16(head, OFFSET_SPACING_MODE) in (0, 1)
    )


def _build_axis(
    points: int,
    segments: int,
    segment_points: tuple,
    starts: tuple,
    steps: tuple,
) -> np.ndarray:
    """Rebuild the wavelength axis from the per-segment start/step table."""
    if segments < 1:
        raise FormatError(
            "the WinISI header declares zero segments",
            offset=OFFSET_SEGMENTS,
            format_name="foss-winisi",
        )
    values: list[np.ndarray] = []
    for index in range(min(segments, MAX_SEGMENT_VALUES)):
        count = int(segment_points[index])
        if count <= 0:
            continue
        start = float(starts[index])
        step = float(steps[index])
        if not math.isfinite(start) or not math.isfinite(step) or step <= 0.0:
            raise FormatError(
                f"segment {index} has an unusable start/step pair",
                offset=OFFSET_SEGMENT_STARTS,
                format_name="foss-winisi",
            )
        values.append(start + step * np.arange(count, dtype=np.float64))
    if not values:
        raise FormatError(
            "the WinISI segment table holds no points",
            offset=OFFSET_SEGMENT_POINTS,
            format_name="foss-winisi",
        )
    axis = np.concatenate(values)
    if axis.size != points:
        raise FormatError(
            f"the segment table builds {axis.size} points, the header declares {points}",
            offset=OFFSET_SEGMENT_POINTS,
            format_name="foss-winisi",
        )
    return axis


def _block_count(data: bytes, record_bytes: int) -> tuple[int, bool, int]:
    """How many sample blocks fit, and whether the trailing index is present.

    Two record spans are possible: a sample block alone, and a block followed by
    its 16 byte index entry. Arithmetic alone is ambiguous because a whole file
    can be divisible by both spans, so the trailing index is validated against
    the block headers before it is believed. When neither span divides the body
    exactly the reader degrades to whole blocks and reports the leftover bytes
    instead of inventing samples from a partial index.
    """
    body = len(data) - HEADER_BYTES
    if body <= 0:
        return 0, False, max(body, 0)

    trailer_span = record_bytes + TRAILER_ENTRY_BYTES
    trailer_blocks, trailer_tail = divmod(body, trailer_span)
    plain_blocks, plain_tail = divmod(body, record_bytes)

    if trailer_tail == 0 and plain_tail == 0:
        # Both spans fit the file; only a matching index disambiguates them.
        if _index_matches(data, record_bytes, trailer_blocks):
            return trailer_blocks, True, 0
        return plain_blocks, False, 0
    if trailer_tail == 0:
        return trailer_blocks, True, 0
    if plain_tail == 0:
        return plain_blocks, False, 0

    if trailer_blocks and _index_matches(data, record_bytes, trailer_blocks):
        return trailer_blocks, True, trailer_tail
    if plain_blocks:
        return plain_blocks, False, plain_tail
    return trailer_blocks, True, trailer_tail


def _index_matches(data: bytes, record_bytes: int, blocks: int) -> bool:
    """True when the trailing 16 byte entries mirror the block headers.

    A real index repeats the sample number and the sequence word of the block it
    points at. A file without an index only reaches this test by coincidence, so
    one mismatching entry is enough to reject the indexed interpretation.
    """
    if blocks <= 0:
        return False
    index_start = HEADER_BYTES + blocks * record_bytes
    if index_start + blocks * TRAILER_ENTRY_BYTES != len(data):
        return False
    for index in range(blocks):
        entry = index_start + index * TRAILER_ENTRY_BYTES
        block = HEADER_BYTES + index * record_bytes
        if data[entry : entry + LENGTH_SAMPLE_NUMBER] == data[block : block + LENGTH_SAMPLE_NUMBER]:
            continue
        entry_sequence = struct.unpack_from("<H", data, entry + SAMPLE_OFFSET_SEQUENCE)[0]
        block_sequence = struct.unpack_from("<H", data, block + SAMPLE_OFFSET_SEQUENCE)[0]
        if entry_sequence != block_sequence:
            return False
    return True


def _constituent_names(data: bytes) -> list[str]:
    """The 32 constituent name slots, lower-cased into target keys."""
    names: list[str] = []
    for slot in range(CONSTITUENT_SLOTS):
        offset = OFFSET_CONSTITUENT_NAMES + slot * LENGTH_CONSTITUENT_NAME
        name = _text(data, offset, LENGTH_CONSTITUENT_NAME)
        names.append(_target_key(name, slot))
    return names


def _target_key(name: str, slot: int) -> str:
    cleaned = name.strip().lower().replace(" ", "_")
    return cleaned or f"constituent_{slot + 1}"


def _targets(names: list[str], values: np.ndarray, constituents: int) -> dict[str, float | None]:
    """Map the active constituent slots to targets; zero means missing."""
    targets: dict[str, float | None] = {}
    for slot in range(constituents):
        value = float(values[slot])
        if not math.isfinite(value):
            targets[names[slot]] = None
            continue
        targets[names[slot]] = None if value == CONSTITUENT_MISSING_SENTINEL else value
    return targets


def _aligned(size: int) -> int:
    """Round a byte count up to the next sample alignment boundary."""
    return int(math.ceil(size / SPECTRUM_ALIGNMENT)) * SPECTRUM_ALIGNMENT


def _u16(data: bytes, offset: int) -> int:
    return struct.unpack_from("<H", data, offset)[0]


def _text(data: bytes, offset: int, length: int) -> str:
    raw = data[offset : offset + length].split(b"\x00", 1)[0]
    return raw.decode(_ASCII, errors="replace").strip()


def _utc(value: int) -> str | None:
    if value == 0:
        return None
    try:
        return datetime.fromtimestamp(value, tz=timezone.utc).isoformat()
    except (OverflowError, OSError, ValueError):
        return None


__all__ = ["detect", "read_winisi"]
