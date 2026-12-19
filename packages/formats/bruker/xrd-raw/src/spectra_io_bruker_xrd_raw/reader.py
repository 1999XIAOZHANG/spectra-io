"""Read Bruker AXS RAW v4 (``RAW4.00``) powder-diffraction files.

Support is deliberately narrow:

* v4 (``RAW4.00``) — single-axis theta-2theta scans are read.
* v3 (``RAW1.01``), v2 (``RAW2``) and v1 (``RAW ``) — recognised by their magic
  and refused with a reason. Their headers are not the v4 layout, so parsing
  them with the v4 walk would produce plausible-looking but wrong intensities.

RAW v4 after a 61-byte preamble is a chain of ``(uint32 type, uint32 length)``
segments. A type of 0 or 160 is not a segment but the marker that a measurement
range follows: the range header declares its own size and its datum stride, and
the intensity is the leading float32 of every datum. The reader walks the chain
instead of assuming a fixed layout, because the two public descriptions
disagree on the absolute offsets for exactly that reason.

Facts and their sources are recorded in ``constants.py``,
``docs/formats/bruker/xrd-raw.md`` and ``docs/provenance.md``.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance, Signal

from .constants import (
    ANODE_OFFSET,
    ANODE_SIZE,
    ANODE_WAVELENGTHS,
    AXIS_LABEL,
    AXIS_UNIT,
    COUNTS_UNIT,
    DATE_OFFSET,
    DATE_SIZE,
    DRIVE_FLAG_OFFSET,
    DRIVE_NAME_OFFSET,
    DRIVE_NAME_SIZE,
    DRIVE_POSITION_OFFSET,
    MAX_HEADER_SIZE,
    MAX_RANGES,
    MIN_DATUM_SIZE,
    OTHER_DRIVES,
    OTHER_SCAN_TYPES,
    PREAMBLE_SIZE,
    RANGE_DATUM_SIZE_OFFSET,
    RANGE_DRIVES_OFFSET,
    RANGE_GENERATOR_OFFSET,
    RANGE_MARKERS,
    RANGE_POINTS_OFFSET,
    RANGE_SCAN_TYPE_OFFSET,
    RANGE_SCAN_TYPE_SIZE,
    RANGE_START_OFFSET,
    RANGE_STEP_TIME_OFFSET,
    RANGE_WAVELENGTH_OFFSET,
    SEGMENT_DRIVE,
    SEGMENT_HEADER_SIZE,
    SEGMENT_KEY_OFFSET,
    SEGMENT_KEY_SIZE,
    SEGMENT_KEYVALUE,
    SEGMENT_SOURCE,
    SEGMENT_VALUE_OFFSET,
    SOURCE_ANODE_OFFSET,
    SOURCE_ANODE_SIZE,
    SOURCE_WAVELENGTH_COUNT,
    SOURCE_WAVELENGTHS_OFFSET,
    SUPPORTED_VERSION,
    TIME_OFFSET,
    TIME_SIZE,
    TWO_THETA_DRIVES,
    TWO_THETA_SCAN_TYPES,
    VERSIONS,
)

FORMAT_NAME = "bruker-xrd-raw"

#: Names of the five tube wavelengths a source segment stores, in file order.
TUBE_WAVELENGTH_NAMES = (
    "kalpha_mean",
    "kalpha1",
    "kalpha2",
    "kbeta",
    "kalpha2_kalpha1_ratio",
)


@dataclass(frozen=True)
class Drive:
    """One goniometer axis as a range header records it."""

    name: str
    flag: int
    position: float


@dataclass(frozen=True)
class Range:
    """One measurement range, located but not yet decoded."""

    index: int
    scan_type: str
    axis_name: str
    axis_assumed: bool
    start: float
    step: float
    n_points: int
    step_time_s: float | None
    generator_kv: float | None
    generator_ma: float | None
    wavelength: float | None
    datum_size: int
    data_at: int
    end: int

    @property
    def angles(self) -> np.ndarray:
        """The 2theta axis implied by the header's start and step."""
        return self.start + self.step * np.arange(self.n_points, dtype=np.float64)


@dataclass(frozen=True)
class RawFile:
    """A parsed RAW v4 file: its file-level facts and every range."""

    version: int
    ranges: tuple[Range, ...]
    keys: dict[str, str]
    anode: str | None
    wavelengths: tuple[float, ...]
    date: str = ""
    time: str = ""


def read_bruker_raw(path: Path | str) -> Dataset:
    """Read a Bruker RAW v4 file into a Dataset."""
    path = Path(path)
    buffer = path.read_bytes()
    parsed = parse_raw(buffer)
    return build_dataset(parsed, buffer, source_path=str(path))


def parse_raw(buffer: bytes) -> RawFile:
    """Parse the bytes of a Bruker RAW file, refusing every version but v4."""
    version = _version(buffer)
    if version != SUPPORTED_VERSION:
        raise _unsupported(version)
    return _read_v4(buffer)


def build_dataset(parsed: RawFile, buffer: bytes, *, source_path: str | None = None) -> Dataset:
    """Turn a parsed RAW file into the canonical Dataset."""
    signals: list[Signal] = []
    records: list[dict[str, object]] = []
    reversed_any = False

    for found in parsed.ranges:
        y = _intensities(buffer, found)
        x = found.angles
        if x.size > 1 and x[0] > x[-1]:
            x = x[::-1].copy()
            y = y[::-1].copy()
            reversed_any = True
        name = f"range {found.index + 1}" if len(parsed.ranges) > 1 else None
        signals.append(
            Signal(
                values=y,
                dims=("x",),
                coords={"x": Axis(x, unit=AXIS_UNIT, label=AXIS_LABEL)},
                name=name,
            )
        )
        records.append(_range_record(found))

    metadata = _metadata(parsed, records)
    if reversed_any:
        metadata["x.reversed"] = True
    if any(found.axis_assumed for found in parsed.ranges):
        metadata["bruker.axis_assumed"] = True

    provenance = Provenance(
        format_name=FORMAT_NAME,
        producer=_producer(parsed),
        source_path=source_path,
        spec_revision="RAW4.00",
        notes=("Bruker AXS RAW v4 single-axis theta-2theta scan",),
    )
    return Dataset(signals=signals, primary=0, metadata=metadata, provenance=provenance)


def _version(buffer: bytes) -> int:
    """The vendor version number, from the magic at offset 0."""
    for magic, version in VERSIONS:
        if buffer.startswith(magic):
            return version
    head = buffer[:8]
    raise _reject(
        f"not a Bruker RAW file: the first bytes are {head!r}, not RAW4.00. "
        "The reader only claims RAW4.00, RAW1.01 and RAW2 files"
    )


def _unsupported(version: int) -> FormatError:
    """The explicit refusal for the versions this release does not read."""
    if version == 1:
        return _reject(
            "Bruker RAW version 1 is not supported: no public description of its "
            "layout exists, so reading it would be guessing at the intensities. "
            "Re-export the scan from DIFFRAC as RAW4.00, .xye or .xy"
        )
    if version == 2:
        return _reject(
            "Bruker RAW version 2 (RAW2) is recognised but not read by this release, "
            "and a multi-range v2 file is out of scope. Only v4 (RAW4.00) "
            "single-axis theta-2theta scans are supported; re-export as RAW4.00"
        )
    return _reject(
        "Bruker RAW version 3 (RAW1.01) is recognised but not read by this release: "
        "its header is a chain of fixed-size records, not the v4 segment chain. "
        "Re-export the scan from DIFFRAC as RAW4.00"
    )


def _read_v4(buffer: bytes) -> RawFile:
    """Walk the v4 segment chain: segments until a range marker, a range, repeat."""
    if len(buffer) < PREAMBLE_SIZE:
        raise _reject(
            f"the file is {len(buffer)} bytes, shorter than the {PREAMBLE_SIZE}-byte "
            "RAW4.00 preamble; the file is truncated"
        )

    keys: dict[str, str] = {}
    anode: str | None = None
    wavelengths: tuple[float, ...] = ()
    ranges: list[Range] = []

    cursor = PREAMBLE_SIZE
    while cursor + 4 <= len(buffer):
        kind = struct.unpack_from("<I", buffer, cursor)[0]
        if kind in RANGE_MARKERS:
            if not any(buffer[cursor:]):
                break
            if len(ranges) >= MAX_RANGES:
                raise _reject(
                    f"the file declares more than {MAX_RANGES} measurement ranges, "
                    "which is not a scan this reader can hold"
                )
            found = _read_range(buffer, cursor, len(ranges))
            ranges.append(found)
            cursor = found.end
            continue

        kind, length = _segment(buffer, cursor)
        if kind == SEGMENT_KEYVALUE:
            key = _text(buffer, cursor + SEGMENT_KEY_OFFSET, SEGMENT_KEY_SIZE).upper()
            if key:
                keys[key] = _text(
                    buffer, cursor + SEGMENT_VALUE_OFFSET, length - SEGMENT_VALUE_OFFSET
                )
        elif kind == SEGMENT_SOURCE:
            wavelengths = _unpack(
                f"<{SOURCE_WAVELENGTH_COUNT}d",
                buffer,
                cursor + SOURCE_WAVELENGTHS_OFFSET,
                "the tube wavelengths",
            )
            anode = _text(buffer, cursor + SOURCE_ANODE_OFFSET, SOURCE_ANODE_SIZE) or None
        cursor += length

    if not ranges:
        raise _reject(
            "the header parses as RAW4.00 but the file holds no measurement range; "
            "it is truncated before its data, or is a settings file rather than a scan"
        )
    if anode is None:
        anode = _reference_anode(buffer)

    return RawFile(
        version=4,
        ranges=tuple(ranges),
        keys=keys,
        anode=anode,
        wavelengths=wavelengths,
        date=_text(buffer, DATE_OFFSET, DATE_SIZE),
        time=_text(buffer, TIME_OFFSET, TIME_SIZE),
    )


def _read_range(buffer: bytes, marker: int, index: int) -> Range:
    """One range, located from the marker at ``marker``."""
    scan_type = _text(buffer, marker + RANGE_SCAN_TYPE_OFFSET, RANGE_SCAN_TYPE_SIZE)
    start, step = _unpack(
        "<dd", buffer, marker + RANGE_START_OFFSET, "a range's start angle and step"
    )
    (n_points,) = _unpack("<I", buffer, marker + RANGE_POINTS_OFFSET, "a range's point count")
    (step_time_ms,) = _unpack("<f", buffer, marker + RANGE_STEP_TIME_OFFSET, "a range's step time")
    generator_kv, generator_ma = _unpack(
        "<ff", buffer, marker + RANGE_GENERATOR_OFFSET, "the generator settings"
    )
    (wavelength,) = _unpack("<d", buffer, marker + RANGE_WAVELENGTH_OFFSET, "a range's wavelength")
    datum_size, header_size = _unpack(
        "<II", buffer, marker + RANGE_DATUM_SIZE_OFFSET, "the datum and header sizes"
    )

    if n_points < 1:
        raise _reject(f"range {index + 1} declares {n_points} points")
    if datum_size < MIN_DATUM_SIZE or datum_size % 4:
        raise _reject(
            f"range {index + 1} declares a datum of {datum_size} bytes; the intensity "
            f"is a float32, so a datum is a multiple of 4 and at least {MIN_DATUM_SIZE}"
        )
    if not np.isfinite(start) or not np.isfinite(step) or step == 0.0:
        raise _reject(
            f"range {index + 1} steps by {step!r} from {start!r}, which is not a scan "
            "this reader can put on an axis"
        )
    if header_size > MAX_HEADER_SIZE:
        raise _reject(
            f"range {index + 1} declares a {header_size}-byte header, which is beyond "
            f"the {MAX_HEADER_SIZE}-byte guard"
        )

    drives = _drives(buffer, marker + RANGE_DRIVES_OFFSET, header_size)
    data_at = marker + RANGE_DRIVES_OFFSET + header_size
    end = data_at + datum_size * n_points
    if end > len(buffer):
        raise _reject(
            f"range {index + 1} declares {n_points} points of {datum_size} bytes from "
            f"offset {data_at}, which needs {end} bytes and the file holds "
            f"{len(buffer)}; the file is truncated"
        )

    axis_name, axis_assumed = _scanned_axis(scan_type, drives, start, index)
    step_time_s = step_time_ms / 1000.0 if 0.0 < step_time_ms < 1e9 else None

    return Range(
        index=index,
        scan_type=scan_type,
        axis_name=axis_name,
        axis_assumed=axis_assumed,
        start=start,
        step=step,
        n_points=n_points,
        step_time_s=step_time_s,
        generator_kv=generator_kv,
        generator_ma=generator_ma,
        wavelength=wavelength,
        datum_size=datum_size,
        data_at=data_at,
        end=end,
    )


def _drives(buffer: bytes, at: int, size: int) -> tuple[Drive, ...]:
    """Every drive record in a range header's nested chain of ``size`` bytes."""
    end = at + size
    if end > len(buffer):
        raise _reject(
            f"the range header declares {size} bytes of drive records at offset {at}, "
            f"past the end of a {len(buffer)}-byte file"
        )

    found: list[Drive] = []
    cursor = at
    while cursor < end:
        kind, length = _segment(buffer, cursor)
        if kind == SEGMENT_DRIVE:
            (flag,) = _unpack("<I", buffer, cursor + DRIVE_FLAG_OFFSET, "a drive flag")
            (position,) = _unpack("<d", buffer, cursor + DRIVE_POSITION_OFFSET, "a drive position")
            name = _text(buffer, cursor + DRIVE_NAME_OFFSET, DRIVE_NAME_SIZE)
            found.append(Drive(name=name, flag=flag, position=position))
        cursor += length
        if cursor > end:
            break

    if cursor != end:
        raise _reject(
            "the range header's segments overrun the bytes it declares: they end at "
            f"offset {cursor} instead of {end}; the header is not the layout this "
            "reader knows"
        )
    return tuple(found)


def _scanned_axis(
    scan_type: str, drives: tuple[Drive, ...], start: float, index: int
) -> tuple[str, bool]:
    """Which axis was stepped, or a refusal when it is recognisably not 2theta."""
    candidates = [drive for drive in drives if drive.flag and abs(drive.position - start) <= 1e-6]
    if len(candidates) == 1:
        name = candidates[0].name
        if _key(name) in TWO_THETA_DRIVES:
            return name, False
        other = OTHER_DRIVES.get(_key(name))
        detail = f" ({other})" if other else ""
        raise _reject(
            f"range {index + 1} steps the {name!r} drive{detail}, not 2theta. Only "
            "single-axis theta-2theta scans are supported; export the coupled "
            "theta-2theta range from DIFFRAC"
        )

    key = scan_type.strip().lower()
    if key in TWO_THETA_SCAN_TYPES:
        return AXIS_LABEL, False
    if key in OTHER_SCAN_TYPES:
        raise _reject(
            f"range {index + 1} is a {scan_type!r} scan "
            f"({OTHER_SCAN_TYPES[key]}), not a theta-2theta profile; export the "
            "coupled theta-2theta range from DIFFRAC"
        )
    return AXIS_LABEL, True


def _intensities(buffer: bytes, found: Range) -> np.ndarray:
    """The leading float32 of every datum, stepped by the declared stride."""
    records = np.frombuffer(
        buffer,
        dtype=np.uint8,
        offset=found.data_at,
        count=found.datum_size * found.n_points,
    ).reshape(found.n_points, found.datum_size)
    y = np.ascontiguousarray(records[:, :MIN_DATUM_SIZE]).view("<f4").reshape(-1)
    y = np.asarray(y, dtype=np.float64)
    if not np.all(np.isfinite(y)):
        bad = int((~np.isfinite(y)).sum())
        raise _reject(
            f"range {found.index + 1}: {bad} of {y.size} intensities are not finite "
            "numbers, so the data block is not float32 at the stride the header declares"
        )
    return y


def _metadata(parsed: RawFile, records: list[dict[str, object]]) -> Metadata:
    metadata = Metadata()
    metadata["x.label"] = AXIS_LABEL
    metadata["x.unit"] = AXIS_UNIT
    metadata["y.unit"] = COUNTS_UNIT
    metadata["bruker.raw_version"] = parsed.version
    metadata["bruker.ranges"] = records

    if parsed.anode:
        metadata["bruker.anode"] = parsed.anode
    if parsed.wavelengths:
        metadata["bruker.tube_wavelengths_angstrom"] = dict(
            zip(TUBE_WAVELENGTH_NAMES, parsed.wavelengths, strict=False)
        )
    table = ANODE_WAVELENGTHS.get(parsed.anode or "")
    if table:
        metadata["bruker.wavelengths_angstrom"] = dict(table)
    if parsed.date:
        metadata["bruker.date"] = parsed.date
    if parsed.time:
        metadata["bruker.time"] = parsed.time
    if parsed.keys:
        metadata["bruker.keys"] = dict(parsed.keys)

    first = parsed.ranges[0]
    metadata["bruker.scan_type"] = first.scan_type
    metadata["bruker.scan_axis"] = first.axis_name
    metadata["bruker.start_angle"] = first.start
    metadata["bruker.step_size"] = first.step
    metadata["bruker.end_angle"] = first.start + first.step * (first.n_points - 1)
    metadata["bruker.step_count"] = first.n_points
    if first.step_time_s is not None:
        metadata["bruker.step_time_s"] = first.step_time_s
    return metadata


def _range_record(found: Range) -> dict[str, object]:
    return {
        "index": found.index,
        "scan_type": found.scan_type,
        "scan_axis": found.axis_name,
        "axis_assumed": found.axis_assumed,
        "start": found.start,
        "step": found.step,
        "end": found.start + found.step * (found.n_points - 1),
        "points": found.n_points,
        "step_time_s": found.step_time_s,
        "generator_kv": found.generator_kv,
        "generator_ma": found.generator_ma,
        "wavelength_angstrom": found.wavelength,
        "datum_size": found.datum_size,
    }


def _producer(parsed: RawFile) -> str | None:
    """A producer string from the file's own key/value segments."""
    return parsed.keys.get("CREATOR") or parsed.keys.get("USER") or None


def _reference_anode(buffer: bytes) -> str | None:
    """The anode at the fixed reference offset, accepted only if it is a known symbol."""
    if len(buffer) < ANODE_OFFSET + ANODE_SIZE:
        return None
    symbol = _text(buffer, ANODE_OFFSET, ANODE_SIZE)
    return symbol if symbol in ANODE_WAVELENGTHS else None


def _segment(buffer: bytes, at: int) -> tuple[int, int]:
    """The ``(type, length)`` at ``at``, with bounds checked."""
    kind, declared = _unpack("<II", buffer, at, "a segment header")
    length = max(declared, SEGMENT_HEADER_SIZE)
    if at + length > len(buffer):
        raise _reject(
            f"a segment of type {kind} at offset {at} declares {length} bytes but "
            f"only {len(buffer) - at} remain; the file is truncated"
        )
    return kind, length


def _text(buffer: bytes, at: int, size: int) -> str:
    """A NUL-padded field decoded permissively, as the vendor writes latin-1."""
    if at < 0 or size <= 0:
        return ""
    return buffer[at : at + size].split(b"\0")[0].decode("latin-1").strip()


def _unpack(fmt: str, buffer: bytes, at: int, what: str) -> tuple:
    """``struct.unpack_from`` that refuses by naming the field, never ``struct.error``."""
    try:
        return struct.unpack_from(fmt, buffer, at)
    except struct.error:
        raise _reject(
            f"the file ends inside {what}: it needs {struct.calcsize(fmt)} bytes at "
            f"offset {at} and holds {len(buffer)}; the file is truncated or is not "
            "the format its magic bytes claim"
        ) from None


def _key(name: str) -> str:
    """Normalise a drive name for the two lookup tables."""
    return name.lower().replace(" ", "").replace("-", "").replace("_", "")


def _reject(reason: str) -> FormatError:
    return FormatError(reason, format_name=FORMAT_NAME)
