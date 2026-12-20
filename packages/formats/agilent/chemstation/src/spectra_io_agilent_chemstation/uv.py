"""Reader for Agilent ChemStation ``.uv`` DAD spectra (type 131).

A ``.uv`` file is a 0x1000-byte header followed by one segment per retention
time (a millisecond stamp). Each segment carries its own wavelength grid and a
delta-encoded value sequence. The result is a two-dimensional signal:
wavelength on ``x`` and retention time on ``series``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from spectra_io import ROLE_SAMPLE, Axis, FormatError, Signal

from .ch import RETENTION_TIME_UNIT, channel_name
from .constants import (
    ABSOLUTE_BASE_MARKER_LE,
    FORMAT_NAME,
    MAX_REASONABLE_VALUE,
    OFFSET_LC,
    OFFSET_METHOD,
    OFFSET_MODULE,
    OFFSET_SOFTWARE,
    OFFSET_TYPE_NAME,
    OFFSET_TYPE_NUMBER,
    OFFSET_UV_CHANNEL,
    OFFSET_UV_FOOTER,
    OFFSET_UV_UNITS,
    OFFSET_UV_VIAL,
    OFFSET_UV_X_LABELS,
    SEGMENT_LABEL_UV,
    UV_HEADER_SIZE,
    UV_MAX_TIME_MINUTES,
    UV_MIN_BODY_BYTES,
    UV_SEGMENT_HEADER_SIZE,
    UV_TERMINATOR,
    UV_TIME_RAW_PER_MINUTE,
    UV_TYPES,
    WAVELENGTH_SCALE,
)
from .header import read_i32_le, read_string, read_u16_le, read_u32_be

WAVELENGTH_UNIT = "nm"
WAVELENGTH_LABEL = "wavelength"
SERIES_LABEL = "retention time"


@dataclass(frozen=True)
class UvData:
    """A decoded ``.uv`` spectrum plus its vendor metadata."""

    signal: Signal
    vendor: dict[str, Any]
    spec_revision: str


def read_uv(raw: bytes, *, source: str, file_size: int | None = None) -> UvData:
    """Decode a ChemStation ``.uv`` spectrum file.

    ``file_size`` comes from ``Path.stat().st_size`` and is the only length
    authority for the ``0x1000`` header and the minimum data body.
    """
    size = len(raw) if file_size is None else file_size
    if size < UV_HEADER_SIZE:
        raise FormatError(
            f"{source}: truncated ChemStation .uv header: need 0x{UV_HEADER_SIZE:X} "
            f"bytes, file has {size}",
            offset=0,
            format_name=FORMAT_NAME,
        )
    if size < UV_HEADER_SIZE + UV_MIN_BODY_BYTES:
        raise FormatError(
            f"{source}: truncated ChemStation .uv data body: file has {size} bytes, "
            f"need at least {UV_HEADER_SIZE + UV_MIN_BODY_BYTES}",
            offset=UV_HEADER_SIZE,
            format_name=FORMAT_NAME,
        )

    type_no = read_string(raw, OFFSET_TYPE_NUMBER)
    if type_no not in UV_TYPES:
        raise FormatError(
            f"{source}: not a ChemStation .uv spectrum (type {type_no!r})",
            offset=OFFSET_TYPE_NUMBER,
            format_name=FORMAT_NAME,
        )

    footer_offset = read_u32_be(raw, OFFSET_UV_FOOTER)
    x_label_count = read_u32_be(raw, OFFSET_UV_X_LABELS)
    if footer_offset and not UV_HEADER_SIZE <= footer_offset < size:
        raise FormatError(
            f"{source}: footer offset 0x{footer_offset:X} is outside the file (0x{size:X} bytes)",
            offset=OFFSET_UV_FOOTER,
            format_name=FORMAT_NAME,
        )
    data_end = footer_offset if footer_offset >= UV_HEADER_SIZE else size

    grid: tuple[int, int, int, int] | None = None
    columns: list[np.ndarray] = []
    times: list[int] = []
    terminated = False
    pos = UV_HEADER_SIZE
    while pos < data_end:
        tail = raw[pos:data_end]
        if not any(tail):
            if len(tail) < len(UV_TERMINATOR):
                raise FormatError(
                    f"{source}: truncated .uv terminator at 0x{pos:X}",
                    offset=pos,
                    format_name=FORMAT_NAME,
                )
            terminated = True
            break
        if pos + UV_SEGMENT_HEADER_SIZE > data_end:
            raise FormatError(
                f"{source}: truncated .uv segment header at 0x{pos:X}",
                offset=pos,
                format_name=FORMAT_NAME,
            )

        segment_index = len(columns)
        label = read_u16_le(raw, pos)
        segment_length = read_u16_le(raw, pos + 2)
        time_raw = read_i32_le(raw, pos + 4)
        low = read_u16_le(raw, pos + 8)
        high = read_u16_le(raw, pos + 10)
        step = read_u16_le(raw, pos + 12)
        if label != SEGMENT_LABEL_UV:
            raise FormatError(
                f"{source}: unexpected .uv segment label {label} at offset 0x{pos:X} "
                f"(expected {SEGMENT_LABEL_UV})",
                offset=pos,
                format_name=FORMAT_NAME,
            )
        if step <= 0 or high < low or (high - low) % step:
            raise FormatError(
                f"{source}: inconsistent .uv wavelength grid in segment {segment_index} "
                f"at 0x{pos:X}: low={low}, high={high}, step={step}",
                offset=pos,
                format_name=FORMAT_NAME,
            )

        point_count = (high - low) // step + 1
        payload_start = pos + UV_SEGMENT_HEADER_SIZE
        values, consumed = _decode_segment(
            raw, payload_start, data_end, point_count, source, segment_index
        )
        record_size = UV_SEGMENT_HEADER_SIZE + consumed
        if segment_length:
            if segment_length < record_size:
                raise FormatError(
                    f"{source}: .uv segment {segment_index} declares {segment_length} bytes "
                    f"but its values need {record_size}",
                    offset=pos,
                    format_name=FORMAT_NAME,
                )
            next_pos = pos + segment_length
        else:
            next_pos = pos + record_size
        if next_pos <= pos or next_pos > data_end:
            raise FormatError(
                f"{source}: .uv segment {segment_index} ends outside the data body",
                offset=pos,
                format_name=FORMAT_NAME,
            )

        current_grid = (low, high, step, point_count)
        if grid is None:
            grid = current_grid
        elif current_grid != grid:
            raise FormatError(
                f"{source}: .uv wavelength grid of segment {segment_index} at 0x{pos:X} "
                "does not match segment 0; refusing to resample",
                offset=pos,
                format_name=FORMAT_NAME,
            )

        columns.append(np.asarray(values, dtype=np.float64))
        times.append(time_raw)
        pos = next_pos

    if footer_offset == 0 and not terminated:
        raise FormatError(
            f"{source}: missing 4-byte .uv terminator at 0x{pos:X}",
            offset=pos,
            format_name=FORMAT_NAME,
        )

    if not columns or grid is None:
        raise FormatError(
            f"{source}: ChemStation .uv file contains no spectra",
            offset=UV_HEADER_SIZE,
            format_name=FORMAT_NAME,
        )

    low, high, step, point_count = grid
    wavelength = (low + step * np.arange(point_count, dtype=np.float64)) / WAVELENGTH_SCALE
    matrix = np.column_stack(columns)
    series, time_confirmed = _time_axis(times)

    vendor: dict[str, Any] = {
        "type": int(type_no),
        "footer_offset": footer_offset,
        "x_label_count": x_label_count,
        "segment_count": len(columns),
        "wavelength_low_nm": low / WAVELENGTH_SCALE,
        "wavelength_high_nm": high / WAVELENGTH_SCALE,
        "wavelength_step_nm": step / WAVELENGTH_SCALE,
        "time_raw": times,
        "scaling": 1.0,
        "scaling_source": "not_in_header",
    }
    if time_confirmed:
        vendor["time_unit"] = RETENTION_TIME_UNIT
        vendor["time_scale"] = UV_TIME_RAW_PER_MINUTE
        vendor["time_scale_source"] = "csv_cross_check"
    else:
        vendor["time_unit_unverified"] = True
    for key, offset in (
        ("type_name", OFFSET_TYPE_NAME),
        ("module", OFFSET_MODULE),
        ("method", OFFSET_METHOD),
        ("software", OFFSET_SOFTWARE),
        ("lc", OFFSET_LC),
        ("units", OFFSET_UV_UNITS),
        ("channel", OFFSET_UV_CHANNEL),
        ("vial", OFFSET_UV_VIAL),
    ):
        value = read_string(raw, offset)
        if value:
            vendor[key] = value

    signal = Signal(
        values=matrix,
        dims=("x", "series"),
        coords={
            "x": Axis(wavelength, unit=WAVELENGTH_UNIT, label=WAVELENGTH_LABEL),
            "series": Axis(
                series,
                unit=RETENTION_TIME_UNIT if time_confirmed else None,
                label=SERIES_LABEL,
            ),
        },
        role=ROLE_SAMPLE,
        name=channel_name(vendor, source),
    )
    return UvData(signal=signal, vendor=vendor, spec_revision="uv-type-131")


def _time_axis(times: list[int]) -> tuple[np.ndarray, bool]:
    """Return the ``series`` axis and whether its minute unit was confirmed.

    The segment stamp is a 32-bit millisecond counter; the captured sample
    cross-checked against a same-instrument ChemStation CSV export
    (``777320 / 60000 = 12.955333 min``, first scan ``0.002 min``). No header
    field states the unit, so the factor is applied only when the file itself
    agrees with it: at least two stamps, non-negative, strictly increasing and
    inside ``UV_MAX_TIME_MINUTES``. Anything else keeps the raw integers with
    ``unit=None`` and ``time_unit_unverified``.
    """
    raw = np.asarray(times, dtype=np.int64)
    if (
        raw.size >= 2
        and bool(np.all(raw >= 0))
        and bool(np.all(np.diff(raw) > 0))
        and float(raw[-1]) <= UV_MAX_TIME_MINUTES * UV_TIME_RAW_PER_MINUTE
    ):
        return raw.astype(np.float64) / UV_TIME_RAW_PER_MINUTE, True
    return raw.astype(np.float64), False


def _decode_segment(
    raw: bytes,
    start: int,
    end: int,
    count: int,
    source: str,
    segment_index: int,
) -> tuple[list[int], int]:
    """Decode one 0x8000/int32-or-int16 delta sequence."""
    pos = start
    base = 0
    values: list[int] = []
    for _ in range(count):
        if pos + 2 > end:
            raise FormatError(
                f"{source}: truncated .uv value in segment {segment_index} at 0x{pos:X}",
                offset=pos,
                format_name=FORMAT_NAME,
            )
        if raw[pos : pos + 2] == ABSOLUTE_BASE_MARKER_LE:
            if pos + 6 > end:
                raise FormatError(
                    f"{source}: truncated .uv absolute value in segment {segment_index} "
                    f"at 0x{pos:X}",
                    offset=pos,
                    format_name=FORMAT_NAME,
                )
            base = int.from_bytes(raw[pos + 2 : pos + 6], "little", signed=True)
            pos += 6
        else:
            base += int.from_bytes(raw[pos : pos + 2], "little", signed=True)
            pos += 2
        if abs(base) >= MAX_REASONABLE_VALUE:
            raise FormatError(
                f"{source}: .uv value overflow in segment {segment_index} at 0x{pos:X}",
                offset=pos,
                format_name=FORMAT_NAME,
            )
        values.append(base)
    return values, pos - start
