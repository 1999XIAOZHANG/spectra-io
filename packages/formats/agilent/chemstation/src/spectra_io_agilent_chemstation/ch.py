"""Readers for the two ``.ch`` data bodies.

Type 179/181 stores a contiguous array of little-endian float64 values. Type
130/30 stores big-endian segments with delta encoding. The type code at
``0x146`` selects the decoder; the reader never guesses from the extension.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from spectra_io import ROLE_SAMPLE, Axis, FormatError, Signal

from .constants import (
    ABSOLUTE_BASE_MARKER,
    CH_HEADER_SIZE,
    CH_TYPES_FLOAT64,
    CH_TYPES_SEGMENTED,
    FORMAT_NAME,
    MAX_REASONABLE_VALUE,
    OFFSET_COUNT,
    OFFSET_DATE,
    OFFSET_FIRMWARE,
    OFFSET_FIRST_RT,
    OFFSET_INSTRUMENT,
    OFFSET_LAST_RT,
    OFFSET_LC,
    OFFSET_METHOD,
    OFFSET_MODULE,
    OFFSET_NOTEBOOK,
    OFFSET_PARENT,
    OFFSET_SCALING,
    OFFSET_SIGNAL,
    OFFSET_SOFTWARE,
    OFFSET_TYPE_NAME,
    OFFSET_TYPE_NUMBER,
    OFFSET_UNITS,
    RT_MS_PER_MINUTE,
    SEGMENT_LABEL_CH,
    SUPPORTED_TYPES,
    UNSUPPORTED_CH_TYPES,
)
from .header import read_f32_be, read_f64_be, read_string, read_u32_be

RETENTION_TIME_UNIT = "min"
RETENTION_TIME_LABEL = "retention time"


@dataclass(frozen=True)
class ChannelData:
    """One decoded channel plus the vendor fields that describe it."""

    signal: Signal
    vendor: dict[str, Any]
    spec_revision: str


def read_ch(raw: bytes, *, source: str, file_size: int | None = None) -> ChannelData:
    """Decode a ChemStation ``.ch`` file selected by its type code.

    ``file_size`` comes from ``Path.stat().st_size``. It is the only length
    authority for the header thresholds; the probe head is truncated and must
    never be compared with ``0x1800``.
    """
    size = len(raw) if file_size is None else file_size
    if size < CH_HEADER_SIZE + 8:
        raise FormatError(
            f"{source}: truncated ChemStation .ch header: need at least "
            f"0x{CH_HEADER_SIZE + 8:X} bytes, file has {size}",
            offset=0,
            format_name=FORMAT_NAME,
        )

    type_no = read_string(raw, OFFSET_TYPE_NUMBER)
    if type_no in UNSUPPORTED_CH_TYPES:
        raise FormatError(
            "ChemStation .ch type 8/81 is not supported; export via ChemStation to CSV/JCAMP",
            format_name=FORMAT_NAME,
        )
    if type_no in CH_TYPES_FLOAT64:
        return _read_float64_body(raw, type_no, source, size)
    if type_no in CH_TYPES_SEGMENTED:
        return _read_segmented_body(raw, type_no, source)

    supported = ", ".join(sorted(SUPPORTED_TYPES))
    raise FormatError(
        f"{source}: unsupported ChemStation .ch type {type_no!r}; supported types: {supported}",
        offset=OFFSET_TYPE_NUMBER,
        format_name=FORMAT_NAME,
    )


def channel_name(vendor: dict[str, Any], source: str) -> str:
    """A short channel name: the signal/channel string before its first comma."""
    for key in ("signal", "channel"):
        text = str(vendor.get(key) or "").strip()
        candidate = text.split(",", 1)[0].strip()
        if candidate:
            return candidate
    return Path(source).stem


def _read_float64_body(raw: bytes, type_no: str, source: str, file_size: int) -> ChannelData:
    count = read_u32_be(raw, OFFSET_COUNT)
    if count < 1:
        raise FormatError(
            f"{source}: ChemStation .ch header declares {count} data points",
            offset=OFFSET_COUNT,
            format_name=FORMAT_NAME,
        )
    first_ms = read_f32_be(raw, OFFSET_FIRST_RT)
    last_ms = read_f32_be(raw, OFFSET_LAST_RT)
    expected = CH_HEADER_SIZE + 8 * count
    if file_size != expected:
        raise FormatError(
            f"{source}: ChemStation .ch length mismatch: header count is {count}, "
            f"expected {expected} bytes (0x{CH_HEADER_SIZE:X} + 8*{count}), "
            f"file has {file_size}",
            offset=CH_HEADER_SIZE,
            format_name=FORMAT_NAME,
        )

    scaling = _scaling(raw, source)
    values = np.frombuffer(raw, dtype="<f8", count=count, offset=CH_HEADER_SIZE).astype(np.float64)
    values = values * scaling

    axis, degraded = _time_axis(first_ms, last_ms, count)
    vendor = _vendor(raw, type_no)
    vendor.update(
        {
            "count": count,
            "first_retention_ms": float(first_ms),
            "last_retention_ms": float(last_ms),
            "scaling": scaling,
        }
    )
    if degraded:
        vendor["axis_degraded"] = True
    return ChannelData(
        signal=_signal(values, axis, channel_name(vendor, source)),
        vendor=vendor,
        spec_revision=f"ch-type-{type_no}",
    )


def _read_segmented_body(raw: bytes, type_no: str, source: str) -> ChannelData:
    first_ms = read_u32_be(raw, OFFSET_FIRST_RT)
    last_ms = read_u32_be(raw, OFFSET_LAST_RT)
    scaling = _scaling(raw, source)
    decoded = _decode_ch_segments(raw, source)
    values = np.asarray(decoded, dtype=np.float64) * scaling

    axis, degraded = _time_axis(float(first_ms), float(last_ms), values.size)
    vendor = _vendor(raw, type_no)
    vendor.update(
        {
            "count": int(values.size),
            "first_retention_ms": int(first_ms),
            "last_retention_ms": int(last_ms),
            "scaling": scaling,
        }
    )
    if degraded:
        vendor["axis_degraded"] = True
    return ChannelData(
        signal=_signal(values, axis, channel_name(vendor, source)),
        vendor=vendor,
        spec_revision=f"ch-type-{type_no}",
    )


def _decode_ch_segments(raw: bytes, source: str) -> list[int]:
    """Decode the big-endian segmented body, keeping one running base value."""
    pos = CH_HEADER_SIZE
    end = len(raw)
    base = 0
    values: list[int] = []

    while True:
        if pos >= end:
            raise FormatError(
                f"{source}: missing 2-byte segment terminator at end of file",
                offset=pos,
                format_name=FORMAT_NAME,
            )
        tail = raw[pos:end]
        if not any(tail):
            if len(tail) < 2:
                raise FormatError(
                    f"{source}: truncated segment terminator at 0x{pos:X}",
                    offset=pos,
                    format_name=FORMAT_NAME,
                )
            break

        label_offset = pos
        label = raw[pos]
        pos += 1
        if label != SEGMENT_LABEL_CH:
            raise FormatError(
                f"{source}: unexpected segment label {label} at offset 0x{label_offset:X} "
                f"(expected {SEGMENT_LABEL_CH})",
                offset=label_offset,
                format_name=FORMAT_NAME,
            )
        if pos >= end:
            raise FormatError(
                f"{source}: truncated segment header at 0x{label_offset:X}",
                offset=label_offset,
                format_name=FORMAT_NAME,
            )
        count = raw[pos]
        pos += 1
        for _ in range(count):
            if pos + 2 > end:
                raise FormatError(
                    f"{source}: truncated delta value at 0x{pos:X}",
                    offset=pos,
                    format_name=FORMAT_NAME,
                )
            if raw[pos : pos + 2] == ABSOLUTE_BASE_MARKER:
                if pos + 6 > end:
                    raise FormatError(
                        f"{source}: truncated absolute value at 0x{pos:X}",
                        offset=pos,
                        format_name=FORMAT_NAME,
                    )
                base = int.from_bytes(raw[pos + 2 : pos + 6], "big", signed=True)
                pos += 6
            else:
                base += int.from_bytes(raw[pos : pos + 2], "big", signed=True)
                pos += 2
            if abs(base) >= MAX_REASONABLE_VALUE:
                raise FormatError(
                    f"{source}: decoded value overflow at 0x{pos:X}",
                    offset=pos,
                    format_name=FORMAT_NAME,
                )
            values.append(base)

    if not values:
        raise FormatError(
            f"{source}: ChemStation .ch body contains no data points",
            offset=CH_HEADER_SIZE,
            format_name=FORMAT_NAME,
        )
    return values


def _scaling(raw: bytes, source: str) -> float:
    scaling = read_f64_be(raw, OFFSET_SCALING)
    if not math.isfinite(scaling):
        raise FormatError(
            f"{source}: invalid scaling factor at 0x{OFFSET_SCALING:X} (read {scaling!r})",
            offset=OFFSET_SCALING,
            format_name=FORMAT_NAME,
        )
    return scaling


def _time_axis(first_ms: float, last_ms: float, count: int) -> tuple[np.ndarray, bool]:
    """Build a retention-time axis in minutes, degrading when it is unusable."""
    if count == 1:
        return np.zeros(1, dtype=np.float64), True
    if not last_ms > first_ms:
        return np.arange(count, dtype=np.float64), True
    axis = np.linspace(first_ms, last_ms, count, dtype=np.float64) / RT_MS_PER_MINUTE
    return axis, False


def _signal(values: np.ndarray, axis: np.ndarray, name: str) -> Signal:
    return Signal(
        values=values,
        dims=("x",),
        coords={"x": Axis(axis, unit=RETENTION_TIME_UNIT, label=RETENTION_TIME_LABEL)},
        role=ROLE_SAMPLE,
        name=name,
    )


def _vendor(raw: bytes, type_no: str) -> dict[str, Any]:
    values = {
        "type": int(type_no),
        "type_name": read_string(raw, OFFSET_TYPE_NAME),
        "notebook": read_string(raw, OFFSET_NOTEBOOK),
        "parent": read_string(raw, OFFSET_PARENT),
        "date": read_string(raw, OFFSET_DATE),
        "module": read_string(raw, OFFSET_MODULE),
        "lc": read_string(raw, OFFSET_LC),
        "method": read_string(raw, OFFSET_METHOD),
        "instrument": read_string(raw, OFFSET_INSTRUMENT),
        "firmware": read_string(raw, OFFSET_FIRMWARE),
        "software": read_string(raw, OFFSET_SOFTWARE),
        "units": read_string(raw, OFFSET_UNITS),
        "signal": read_string(raw, OFFSET_SIGNAL),
    }
    return {key: value for key, value in values.items() if value != ""}
