"""Read JEOL Delta ``.jdf`` 1D time-domain data.

The file is a fixed 1360-byte big-endian header followed by a parameter table
and one or more float sections. The header's endian byte switches the byte order
of everything after the header, so the parameter and data sections are decoded
with that order while the header itself is always big-endian.

This release reads one acquisition dimension whose x unit is seconds: a raw
FID. Processed frequency-domain spectra (x unit ppm), 2D files, TPPI/Envelope
axes and any other unverified variant are refused with an actionable message
instead of being half-read.
"""

from __future__ import annotations

import math
import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from spectra_io import (
    ROLE_FID,
    ROLE_UNKNOWN,
    Axis,
    Dataset,
    FormatError,
    Metadata,
    Provenance,
    Signal,
)

from .constants import (
    AUTHOR_OFFSET,
    AUTHOR_SIZE,
    AXIS_LABEL,
    AXIS_START_OFFSET,
    AXIS_STOP_OFFSET,
    AXIS_TITLE_SIZE,
    AXIS_TITLES_OFFSET,
    AXIS_TYPES,
    AXIS_TYPES_OFFSET,
    BASE_FREQUENCY_OFFSET,
    BASE_UNITS,
    COMMENT_OFFSET,
    COMMENT_SIZE,
    CREATION_TIME_OFFSET,
    DATA_FORMATS,
    DATA_KIND_OFFSET,
    DATA_LENGTH_OFFSET,
    DATA_START_OFFSET,
    DATA_TYPE_BYTES,
    DATA_TYPES,
    DIMENSION_COUNT_OFFSET,
    ENDIAN_CODES,
    ENDIAN_OFFSET,
    ENDIAN_ORDER,
    FID_SECTION_COUNTS,
    FILE_IDENTIFIER,
    HEADER_SIZE,
    MAJOR_VERSION_OFFSET,
    MAX_PARAM_ENTRIES,
    META,
    MINOR_VERSION_OFFSET,
    MULTI_DIMENSIONAL_FORMATS,
    P_DECIMATION_RATE,
    P_EXPERIMENT,
    P_FIELD_STRENGTH,
    P_FILTER_FACTOR,
    P_PROBE_ID,
    P_RELAXATION_DELAY,
    P_SAMPLE_ID,
    P_SCANS,
    P_SOLVENT,
    P_TEMP_GET,
    P_X90,
    P_X_ACQ_TIME,
    P_X_DOMAIN,
    P_X_FREQ,
    P_X_OFFSET,
    P_X_POINTS,
    P_X_RESOLUTION,
    P_X_SWEEP,
    P_X_SWEEP_CLIPPED,
    PARAM_ENTRY_SIZE,
    PARAM_HEADER_SIZE,
    PARAM_LENGTH_OFFSET,
    PARAM_NAME_OFFSET,
    PARAM_NAME_SIZE,
    PARAM_START_OFFSET,
    PARAM_STRING_SIZE,
    PARAM_TYPE_OFFSET,
    PARAM_UNIT_OFFSET,
    PARAM_VALUE_OFFSET,
    POINTS_OFFSET,
    REVERSED_OFFSET,
    SITE_OFFSET,
    SITE_SIZE,
    SUPPORTED_MAJOR_VERSION,
    TEMPERATURE_KELVIN_OFFSET,
    TIME_UNIT,
    TITLE_OFFSET,
    TITLE_SIZE,
    UNIT_CELSIUS,
    UNIT_KELVIN,
    UNIT_PPM,
    UNIT_PREFIX_EXPONENT,
    UNIT_PREFIXES,
    UNIT_SECOND,
    UNITS_OFFSET,
    VALUE_TYPES,
)

#: The format key, used in errors and provenance.
FORMAT_NAME = "jeol-jdf"

_SUGGESTION = "Export the data from JEOL Delta as JCAMP-DX or CSV and read that instead."


@dataclass(frozen=True)
class _Header:
    """The fields of the fixed header this reader uses."""

    version: str
    endian: str
    order: str
    dimensions: int
    data_type: str
    data_format: str
    data_format_code: int
    axis_types: tuple[str, ...]
    unit_prefixes: tuple[str | None, ...]
    unit_bases: tuple[str, ...]
    title: str
    site: str
    author: str
    comment: str
    creation_date: str | None
    points: tuple[int, ...]
    axis_start: tuple[float, ...]
    axis_stop: tuple[float, ...]
    axis_titles: tuple[str, ...]
    base_frequency: tuple[float, ...]
    reversed_flags: tuple[bool, ...]
    param_start: int
    param_length: int
    data_start: int
    data_length: int


@dataclass(frozen=True)
class _Parameter:
    """One parameter entry, with its name preserved and a lowercase key."""

    name: str
    key: str
    value: object
    value_type: str | None
    prefix: str | None
    unit: str


def read_jeol_jdf(path: Path | str) -> Dataset:
    """Read a 1D time-domain JEOL Delta ``.jdf`` file into a Dataset."""
    path = Path(path)
    raw = path.read_bytes()
    header = _parse_header(raw, path)
    _require_supported_1d_fid(header, path)
    params = _parse_parameters(raw, header, path)

    points = header.points[0]
    if points < 2:
        _fail(path, f"declares {points} data points; a time axis needs at least two.")

    sweep_hz = _magnitude(params, P_X_SWEEP)
    if sweep_hz is None or not math.isfinite(sweep_hz) or sweep_hz <= 0:
        _fail(
            path,
            "has no usable X_SWEEP (a positive spectral width in Hz), so the time "
            "axis cannot be rebuilt. " + _SUGGESTION,
        )

    sections = _read_sections(raw, header, path, points)
    time = np.arange(points, dtype=np.float64) / sweep_hz
    axis = Axis(time, unit=TIME_UNIT, label=AXIS_LABEL)
    signals = [
        Signal(
            values=sections["re"],
            dims=("x",),
            coords={"x": axis},
            role=ROLE_FID,
            name="fid",
        )
    ]
    if "im" in sections:
        signals.append(
            Signal(
                values=sections["im"],
                dims=("x",),
                coords={"x": axis},
                role=ROLE_UNKNOWN,
                name="fid imaginary",
            )
        )

    metadata = _build_metadata(header, params, points, sweep_hz, sections)
    provenance = Provenance(
        format_name=FORMAT_NAME,
        producer="JEOL Delta",
        source_path=str(path),
        spec_revision=f"JDF {header.version}",
        notes=(
            "structure facts from MIT references jeolconverter 1.0.4, "
            "nmr-parser 3.0.3 and opennmr 0.14.0 (track A)",
            "1D time-domain FID only; synthetic fixture, real files checked "
            "locally and never committed",
        ),
    )
    return Dataset(signals=tuple(signals), metadata=metadata, provenance=provenance)


def _fail(path: Path, message: str) -> None:
    raise FormatError(f"{path.name} {message}", format_name=FORMAT_NAME)


# --------------------------------------------------------------------------- #
# header
# --------------------------------------------------------------------------- #


def _parse_header(raw: bytes, path: Path) -> _Header:
    if len(raw) >= len(FILE_IDENTIFIER) and raw[: len(FILE_IDENTIFIER)] != FILE_IDENTIFIER:
        _fail(
            path,
            "does not start with the JEOL.NMR identifier; it is not a JEOL .jdf file. "
            + _SUGGESTION,
        )
    if len(raw) < HEADER_SIZE:
        _fail(
            path,
            f"is {len(raw)} bytes, shorter than the {HEADER_SIZE}-byte JDF header; "
            "the file is truncated. " + _SUGGESTION,
        )

    endian_code = raw[ENDIAN_OFFSET]
    endian = ENDIAN_CODES.get(endian_code)
    if endian is None:
        _fail(path, f"has an unknown endian byte {endian_code} at offset {ENDIAN_OFFSET}.")
    order = ENDIAN_ORDER[endian]

    major = raw[MAJOR_VERSION_OFFSET]
    minor = struct.unpack_from(">H", raw, MINOR_VERSION_OFFSET)[0]
    version = f"{major}.{minor}"
    if major != SUPPORTED_MAJOR_VERSION:
        _fail(
            path,
            f"is a JDF {version} file; this reader implements the verified 1.x layout. "
            + _SUGGESTION,
        )

    kind = raw[DATA_KIND_OFFSET]
    format_code = kind & 0b0011_1111
    unit_prefixes = []
    unit_bases = []
    for axis in range(8):
        prefix, base = _unit(raw, UNITS_OFFSET + axis * 2)
        unit_prefixes.append(prefix)
        unit_bases.append(base)

    return _Header(
        version=version,
        endian=endian,
        order=order,
        dimensions=raw[DIMENSION_COUNT_OFFSET],
        data_type=DATA_TYPES.get(kind >> 6, "Reserved"),
        data_format=DATA_FORMATS.get(format_code, f"Unknown ({format_code})"),
        data_format_code=format_code,
        axis_types=tuple(
            AXIS_TYPES.get(code, f"Unknown ({code})")
            for code in raw[AXIS_TYPES_OFFSET : AXIS_TYPES_OFFSET + 8]
        ),
        unit_prefixes=tuple(unit_prefixes),
        unit_bases=tuple(unit_bases),
        title=_text(raw[TITLE_OFFSET : TITLE_OFFSET + TITLE_SIZE]),
        site=_text(raw[SITE_OFFSET : SITE_OFFSET + SITE_SIZE]),
        author=_text(raw[AUTHOR_OFFSET : AUTHOR_OFFSET + AUTHOR_SIZE]),
        comment=_text(raw[COMMENT_OFFSET : COMMENT_OFFSET + COMMENT_SIZE]),
        creation_date=_decode_date(raw[CREATION_TIME_OFFSET : CREATION_TIME_OFFSET + 4]),
        points=struct.unpack_from(">8I", raw, POINTS_OFFSET),
        axis_start=struct.unpack_from(">8d", raw, AXIS_START_OFFSET),
        axis_stop=struct.unpack_from(">8d", raw, AXIS_STOP_OFFSET),
        axis_titles=tuple(
            _text(raw[AXIS_TITLES_OFFSET + axis * AXIS_TITLE_SIZE :][:AXIS_TITLE_SIZE])
            for axis in range(8)
        ),
        base_frequency=struct.unpack_from(">8d", raw, BASE_FREQUENCY_OFFSET),
        reversed_flags=tuple(bool(value) for value in raw[REVERSED_OFFSET : REVERSED_OFFSET + 8]),
        param_start=struct.unpack_from(">I", raw, PARAM_START_OFFSET)[0],
        param_length=struct.unpack_from(">I", raw, PARAM_LENGTH_OFFSET)[0],
        data_start=struct.unpack_from(">I", raw, DATA_START_OFFSET)[0],
        data_length=struct.unpack_from(">Q", raw, DATA_LENGTH_OFFSET)[0],
    )


def _unit(raw: bytes, offset: int) -> tuple[str | None, str]:
    descriptor = raw[offset]
    prefix_code = descriptor >> 4
    base_code = struct.unpack_from("b", raw, offset + 1)[0]
    prefix = UNIT_PREFIXES[prefix_code] if prefix_code < len(UNIT_PREFIXES) else None
    base = BASE_UNITS.get(base_code, f"Unknown ({base_code})")
    return prefix, base


def _decode_date(block: bytes) -> str | None:
    year = 1990 + (block[0] >> 1)
    month = ((block[0] << 3) & 0b1000) + (block[1] >> 5)
    day = block[2] & 0b1_1111
    if not (1 <= month <= 12 and 1 <= day <= 31):
        return None
    return f"{year:04d}-{month:02d}-{day:02d}"


def _text(block: bytes) -> str:
    return block.decode("ascii", errors="replace").replace("\x00", "").strip()


# --------------------------------------------------------------------------- #
# supported subset
# --------------------------------------------------------------------------- #


def _require_supported_1d_fid(header: _Header, path: Path) -> None:
    if header.data_format != "One_D":
        if header.data_format_code in MULTI_DIMENSIONAL_FORMATS:
            _fail(
                path,
                f"is a {header.data_format} JDF with {header.dimensions} dimensions; "
                "this release reads 1D time-domain data only. " + _SUGGESTION,
            )
        _fail(path, f"uses the unknown data format {header.data_format}. " + _SUGGESTION)

    if header.dimensions != 1:
        _fail(
            path,
            f"declares {header.dimensions} acquisition dimensions; this release reads 1D "
            "time-domain data only. " + _SUGGESTION,
        )

    if header.data_type not in DATA_TYPE_BYTES:
        _fail(
            path,
            f"stores {header.data_type} data; only 32-bit and 64-bit IEEE floats are "
            "verified. " + _SUGGESTION,
        )

    axis_type = header.axis_types[0]
    if axis_type not in FID_SECTION_COUNTS:
        _fail(
            path,
            f"uses dataAxisType {axis_type!r}; only Real, Complex and Real_Complex are "
            "verified for a 1D time-domain axis. " + _SUGGESTION,
        )

    unit = header.unit_bases[0]
    if unit == UNIT_PPM:
        _fail(
            path,
            "stores a frequency-domain (Ppm) spectrum; this release reads time-domain "
            "1D FIDs only. " + _SUGGESTION,
        )
    if unit != UNIT_SECOND:
        _fail(
            path,
            f"has x unit {unit!r}; a 1D FID is only verified with the Second unit. "
            + _SUGGESTION,
        )


# --------------------------------------------------------------------------- #
# parameter table
# --------------------------------------------------------------------------- #


def _parse_parameters(raw: bytes, header: _Header, path: Path) -> dict[str, _Parameter]:
    start = header.param_start
    order = header.order
    if start < HEADER_SIZE or start + PARAM_HEADER_SIZE > len(raw):
        _fail(
            path,
            f"points at a parameter table at offset {start}, outside the "
            f"{len(raw)}-byte file.",
        )

    entry_size, _low, high, _total = struct.unpack_from(order + "4I", raw, start)
    if entry_size != PARAM_ENTRY_SIZE:
        _fail(
            path,
            f"declares {entry_size}-byte parameter entries; the verified layout uses "
            f"{PARAM_ENTRY_SIZE}. " + _SUGGESTION,
        )
    count = high + 1
    if count < 1 or count > MAX_PARAM_ENTRIES:
        _fail(path, f"declares an implausible parameter count ({count}).")

    first = start + PARAM_HEADER_SIZE
    end = first + count * entry_size
    limit = start + header.param_length if header.param_length else len(raw)
    if end > min(len(raw), limit):
        _fail(
            path,
            f"has a parameter table that needs {end} bytes but the file only provides "
            f"{min(len(raw), limit)}.",
        )

    params: dict[str, _Parameter] = {}
    for index in range(count):
        base = first + index * entry_size
        name = _param_text(
            raw[base + PARAM_NAME_OFFSET : base + PARAM_NAME_OFFSET + PARAM_NAME_SIZE]
        )
        if not name:
            continue
        prefix, unit = _unit(raw, base + PARAM_UNIT_OFFSET)
        type_code = struct.unpack_from(order + "i", raw, base + PARAM_TYPE_OFFSET)[0]
        parameter = _Parameter(
            name=name,
            key=name.lower(),
            value=_param_value(raw, base + PARAM_VALUE_OFFSET, type_code, order),
            value_type=VALUE_TYPES.get(type_code),
            prefix=prefix,
            unit=unit,
        )
        params.setdefault(parameter.key, parameter)
    return params


def _param_value(raw: bytes, offset: int, type_code: int, order: str) -> object:
    if type_code == 0:
        return _param_text(raw[offset : offset + PARAM_STRING_SIZE])
    if type_code == 1:
        return struct.unpack_from(order + "i", raw, offset)[0]
    if type_code == 2:
        return struct.unpack_from(order + "d", raw, offset)[0]
    if type_code == 3:
        return struct.unpack_from(order + "dd", raw, offset)
    if type_code == 4:
        return struct.unpack_from(order + "i", raw, offset)[0]
    return None


def _param_text(block: bytes) -> str:
    text = block.decode("ascii", errors="replace")
    return "".join(char for char in text if char not in " \x00")


def _magnitude(params: dict[str, _Parameter], key: str) -> float | None:
    parameter = params.get(key)
    if parameter is None or not isinstance(parameter.value, (int, float)):
        return None
    exponent = UNIT_PREFIX_EXPONENT.get(parameter.prefix)
    if exponent is None:
        return None
    return float(parameter.value) * 10.0**exponent


def _integer(params: dict[str, _Parameter], key: str) -> int | None:
    parameter = params.get(key)
    if parameter is None:
        return None
    if isinstance(parameter.value, int):
        return parameter.value
    if isinstance(parameter.value, float) and parameter.value.is_integer():
        return int(parameter.value)
    return None


# --------------------------------------------------------------------------- #
# data
# --------------------------------------------------------------------------- #


def _read_sections(
    raw: bytes, header: _Header, path: Path, points: int
) -> dict[str, np.ndarray]:
    axis_type = header.axis_types[0]
    sections = FID_SECTION_COUNTS[axis_type]
    itemsize = DATA_TYPE_BYTES[header.data_type]
    start = header.data_start
    if start < HEADER_SIZE:
        _fail(path, f"points at a data section at offset {start}, inside the header.")

    needed = points * itemsize * sections
    if start + needed > len(raw):
        _fail(
            path,
            f"is truncated: {sections} section(s) of {points} points at {start} need "
            f"{needed} bytes, but the file ends at {len(raw)}.",
        )

    dtype = np.dtype(header.order + ("f8" if itemsize == 8 else "f4"))
    block = np.frombuffer(raw, dtype=dtype, count=points * sections, offset=start)
    block = block.astype(np.float64)
    values = {"re": block[:points]}
    if sections == 2:
        values["im"] = block[points : points * 2]
    return values


# --------------------------------------------------------------------------- #
# metadata
# --------------------------------------------------------------------------- #


def _build_metadata(
    header: _Header,
    params: dict[str, _Parameter],
    points: int,
    sweep_hz: float,
    sections: dict[str, np.ndarray],
) -> Metadata:
    metadata = Metadata(
        {
            META + "file_identifier": FILE_IDENTIFIER.decode("ascii"),
            META + "version": header.version,
            META + "endian": header.endian,
            META + "data_type": header.data_type,
            META + "data_format": header.data_format,
            META + "axis_type": header.axis_types[0],
            META + "data_units": list(header.unit_bases[: header.dimensions]),
            META + "points": points,
            META + "data_sections": list(sections),
            META + "complex": "im" in sections,
            META + "dwell_time_s": 1.0 / sweep_hz,
            META + "x_sweep_hz": sweep_hz,
            META + "data_axis_start": header.axis_start[0],
            META + "data_axis_stop": header.axis_stop[0],
            META + "reversed": header.reversed_flags[0],
            META + "axis_titles": list(header.axis_titles[: header.dimensions]),
            META + "base_frequency_mhz": header.base_frequency[0],
            META + "parameters": {item.name: item.value for item in params.values()},
            "x.unit": TIME_UNIT,
        }
    )

    for key, value in (
        ("title", header.title),
        ("site", header.site),
        ("author", header.author),
        ("comment", header.comment),
    ):
        if value:
            metadata[META + key] = value
    if header.creation_date:
        metadata[META + "creation_date"] = header.creation_date

    for key, param_key in (
        ("nucleus", P_X_DOMAIN),
        ("sample_id", P_SAMPLE_ID),
        ("solvent", P_SOLVENT),
        ("experiment", P_EXPERIMENT),
    ):
        value = _string(params, param_key)
        if value is not None:
            metadata[META + key] = value

    for key, param_key in (
        ("x_freq_hz", P_X_FREQ),
        ("x_offset_ppm", P_X_OFFSET),
        ("x_acq_time_s", P_X_ACQ_TIME),
        ("x_sweep_clipped_hz", P_X_SWEEP_CLIPPED),
        ("x_resolution_hz", P_X_RESOLUTION),
        ("field_strength_t", P_FIELD_STRENGTH),
        ("relaxation_delay_s", P_RELAXATION_DELAY),
        ("pulse_width_90_s", P_X90),
        ("decimation_rate", P_DECIMATION_RATE),
    ):
        value = _magnitude(params, param_key)
        if value is not None:
            metadata[META + key] = value

    for key, param_key in (
        ("x_points", P_X_POINTS),
        ("scans", P_SCANS),
        ("digital_filter_factor", P_FILTER_FACTOR),
    ):
        value = _integer(params, param_key)
        if value is not None:
            metadata[META + key] = value

    probe = params.get(P_PROBE_ID)
    if probe is not None and isinstance(probe.value, (str, int, float)):
        metadata[META + "probe_id"] = probe.value

    temperature = _magnitude(params, P_TEMP_GET)
    if temperature is not None:
        unit = params[P_TEMP_GET].unit
        if unit == UNIT_CELSIUS:
            metadata[META + "temperature_c"] = temperature
            metadata[META + "temperature_k"] = temperature + TEMPERATURE_KELVIN_OFFSET
        elif unit == UNIT_KELVIN:
            metadata[META + "temperature_k"] = temperature
        else:
            metadata[META + "temperature"] = temperature
            metadata[META + "temperature_unit"] = unit

    return metadata


def _string(params: dict[str, _Parameter], key: str) -> str | None:
    parameter = params.get(key)
    if parameter is None or not isinstance(parameter.value, str):
        return None
    return parameter.value or None


__all__ = ["FORMAT_NAME", "read_jeol_jdf"]
