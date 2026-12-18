"""Read VIAVI MicroNIR ``.sam`` containers into the canonical Dataset.

The file is a .NET ``BinaryWriter`` stream. The header is parsed field by
field; a file whose magic or counts do not hold is rejected with an export
suggestion instead of being guessed at.

Two signals come out of one file:

- ``absorbance`` on an interpolated wavelength axis (``sample`` role);
- ``raw_single_beam`` on a detector-pixel index (``raw`` role), because only the
  first channels map onto the wavelength grid.
"""

from __future__ import annotations

import datetime
import struct
from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance, Signal

from .constants import (
    CONFIDENCE,
    DEFAULT_CHANNEL_COUNT,
    DEFAULT_RAW_PIXEL_COUNT,
    EXPORT_SUGGESTION,
    EXTENSIONS,
    MAGIC,
    MAGIC_TAG,
    MAX_CHANNEL_COUNT,
    ROLE_RAW,
    TICKS_AT_UNIX_EPOCH,
    TICKS_MASK,
    VARINT_CONTINUATION,
    VARINT_MASK,
    VARINT_MAX_BYTES,
    WAVELENGTH_SOURCE,
)


class _Reader:
    """A bounds-checked reader for the .NET ``BinaryWriter`` primitives."""

    def __init__(self, data: bytes) -> None:
        self.data = data
        self.offset = 0

    def take(self, count: int, what: str) -> bytes:
        end = self.offset + count
        if count < 0 or end > len(self.data):
            raise _reject(f"the file ends inside the {what}")
        chunk = self.data[self.offset : end]
        self.offset = end
        return chunk

    def string(self, what: str) -> str:
        length = self.varint(what)
        raw = self.take(length, what)
        return raw.decode("utf-8", errors="replace").strip("\x00").strip()

    def varint(self, what: str) -> int:
        value = 0
        for shift in range(0, VARINT_MAX_BYTES * 7, 7):
            byte = self.take(1, f"{what} length prefix")[0]
            value |= (byte & VARINT_MASK) << shift
            if not byte & VARINT_CONTINUATION:
                return value
        raise _reject(f"the {what} length prefix is longer than {VARINT_MAX_BYTES} bytes")

    def int32(self, what: str) -> int:
        return struct.unpack("<i", self.take(4, what))[0]

    def int64(self, what: str) -> int:
        return struct.unpack("<q", self.take(8, what))[0]

    def float32(self, what: str) -> float:
        return struct.unpack("<f", self.take(4, what))[0]

    def float64(self, what: str) -> float:
        return struct.unpack("<d", self.take(8, what))[0]

    def float64_array(self, count: int, what: str) -> np.ndarray:
        raw = self.take(count * 8, what)
        return np.frombuffer(raw, dtype="<f8").astype(np.float64, copy=True)


def read_micronir_sam(path: Path | str) -> Dataset:
    """Read one VIAVI MicroNIR ``.sam`` file into a Dataset."""
    path = Path(path)
    return parse_micronir_sam(path.read_bytes(), source_path=str(path))


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head starts with the MicroNIR ``MNIR`` tag."""
    if suffix and suffix.lower() not in EXTENSIONS:
        return False
    return head.startswith(MAGIC)


def parse_micronir_sam(data: bytes, *, source_path: str | None = None) -> Dataset:
    """Parse the bytes of a MicroNIR ``.sam`` file."""
    if not data.startswith(MAGIC):
        raise _reject("the file does not start with the MicroNIR 'MNIR' tag")

    reader = _Reader(data)
    magic = reader.string("magic tag")
    if magic != MAGIC_TAG.decode("ascii"):
        raise _reject(f"the magic tag is {magic!r}, not 'MNIR'")

    version = reader.string("format version")
    format_field = reader.int32("format field")
    channel_count = reader.int32("channel count")
    raw_pixel_count = reader.int32("raw pixel count")
    reserved_field = reader.int32("reserved field")
    model = reader.int32("instrument model")
    sample_name = reader.string("sample name")
    sample_identifier = reader.string("sample identifier")
    instrument_serial = reader.string("instrument serial")
    scan_count = reader.float64("scan count")
    wavelength_first = reader.float64("first wavelength")
    wavelength_last = reader.float64("last wavelength")
    raw_ticks = reader.int64("acquisition timestamp")
    integration_time_ms = reader.float32("integration time")
    operator = reader.string("operator")

    _validate_counts(channel_count, raw_pixel_count, len(data), reader.offset)
    if not np.isfinite(wavelength_first) or not np.isfinite(wavelength_last):
        raise _reject("the wavelength endpoints are not finite")
    if wavelength_last <= wavelength_first:
        raise _reject(
            f"the wavelength endpoints are not ascending ({wavelength_first} -> {wavelength_last})"
        )

    absorbance = reader.float64_array(channel_count, "absorbance array")
    raw_single_beam = reader.float64_array(raw_pixel_count, "raw single-beam array")

    axis = _wavelength_axis(wavelength_first, wavelength_last, channel_count)
    pixel_axis = np.arange(raw_pixel_count, dtype=np.float64)

    signals = (
        Signal(
            values=absorbance,
            dims=("x",),
            coords={"x": Axis(axis, unit="nm", label="wavelength")},
            role="sample",
            name="absorbance",
        ),
        Signal(
            values=raw_single_beam,
            dims=("x",),
            coords={"x": Axis(pixel_axis, unit="pixel", label="detector pixel")},
            role=ROLE_RAW,
            name="raw_single_beam",
        ),
    )

    metadata = _metadata(
        version=version,
        format_field=format_field,
        channel_count=channel_count,
        raw_pixel_count=raw_pixel_count,
        reserved_field=reserved_field,
        model=model,
        sample_name=sample_name,
        sample_identifier=sample_identifier,
        instrument_serial=instrument_serial,
        scan_count=scan_count,
        wavelength_first=wavelength_first,
        wavelength_last=wavelength_last,
        raw_ticks=raw_ticks,
        integration_time_ms=integration_time_ms,
        operator=operator,
    )
    provenance = Provenance(
        format_name="viavi-micronir-sam",
        producer="VIAVI Solutions (MicroNIR)",
        source_path=source_path,
        notes=(
            "MicroNIR .sam container",
            "header reverse engineered; no vendor sample",
        ),
    )
    return Dataset(signals=signals, primary=0, metadata=metadata, provenance=provenance)


def _reject(reason: str) -> FormatError:
    return FormatError(
        f"{reason}; the viavi-micronir-sam reader only accepts a MicroNIR .sam "
        f"container. {EXPORT_SUGGESTION}",
        format_name="viavi-micronir-sam",
    )


def _validate_counts(channel_count: int, raw_pixel_count: int, size: int, offset: int) -> None:
    if channel_count <= 0 or raw_pixel_count <= 0:
        raise _reject(
            f"the header declares non-positive counts (channels={channel_count}, "
            f"raw pixels={raw_pixel_count})"
        )
    if channel_count > MAX_CHANNEL_COUNT or raw_pixel_count > MAX_CHANNEL_COUNT:
        raise _reject(
            f"the header declares implausible counts (channels={channel_count}, "
            f"raw pixels={raw_pixel_count})"
        )
    needed = offset + (channel_count + raw_pixel_count) * 8
    if needed > size:
        raise _reject(f"the data section needs {needed} bytes but the file has {size}")


def _wavelength_axis(first: float, last: float, count: int) -> np.ndarray:
    if count == 1:
        return np.asarray([first], dtype=np.float64)
    step = (last - first) / (count - 1)
    return first + step * np.arange(count, dtype=np.float64)


def _timestamp(raw_ticks: int) -> str | None:
    ticks = raw_ticks & TICKS_MASK
    if ticks <= 0:
        return None
    unix_ticks = ticks - TICKS_AT_UNIX_EPOCH
    try:
        moment = datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc) + (
            datetime.timedelta(microseconds=unix_ticks // 10)
        )
    except OverflowError:
        return None
    if not 1970 <= moment.year <= 2200:
        return None
    return moment.isoformat()


def _metadata(
    *,
    version: str,
    format_field: int,
    channel_count: int,
    raw_pixel_count: int,
    reserved_field: int,
    model: int,
    sample_name: str,
    sample_identifier: str,
    instrument_serial: str,
    scan_count: float,
    wavelength_first: float,
    wavelength_last: float,
    raw_ticks: int,
    integration_time_ms: float,
    operator: str,
) -> Metadata:
    metadata = Metadata()
    metadata["x.unit"] = "nm"
    metadata["x.label"] = "wavelength"
    metadata["y.label"] = "absorbance"
    metadata["viavi.format"] = "viavi-micronir-sam"
    metadata["viavi.version"] = version
    metadata["viavi.format_field"] = format_field
    metadata["viavi.reserved_field"] = reserved_field
    metadata["viavi.instrument_model"] = model
    metadata["viavi.channel_count"] = channel_count
    metadata["viavi.raw_pixel_count"] = raw_pixel_count
    metadata["viavi.scan_count"] = scan_count
    metadata["viavi.integration_time_ms"] = integration_time_ms
    metadata["viavi.wavelength_first_nm"] = wavelength_first
    metadata["viavi.wavelength_last_nm"] = wavelength_last
    metadata["viavi.wavelength_source"] = WAVELENGTH_SOURCE
    metadata["viavi.role_note"] = (
        "raw_single_beam uses the plugin-local 'raw' role; the absorbance signal "
        "is the sample signal"
    )
    metadata["viavi.confidence"] = CONFIDENCE
    metadata["viavi.header_reverse_engineered"] = True
    metadata["viavi.synthetic_only"] = True
    if sample_name:
        metadata["sample.id"] = sample_name
    if sample_identifier:
        metadata["viavi.sample_identifier"] = sample_identifier
    if instrument_serial:
        metadata["instrument.serial"] = instrument_serial
    if operator:
        metadata["viavi.operator"] = operator
    acquired_at = _timestamp(raw_ticks)
    if acquired_at:
        metadata["acquired_at"] = acquired_at
    return metadata


__all__ = [
    "DEFAULT_CHANNEL_COUNT",
    "DEFAULT_RAW_PIXEL_COUNT",
    "EXTENSIONS",
    "detect",
    "parse_micronir_sam",
    "read_micronir_sam",
]
