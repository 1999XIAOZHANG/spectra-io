"""Read ASD FieldSpec binary files, revisions 1, 6, 7 and 8."""

from __future__ import annotations

import struct
from pathlib import Path

import numpy as np
from spectra_io import (
    ROLE_REFERENCE,
    ROLE_SAMPLE,
    Axis,
    Dataset,
    FormatError,
    Metadata,
    Provenance,
    Signal,
)

from .constants import (
    CALIBRATION_TYPES,
    CLASSIFIER_FIELDS,
    DATA_FORMATS,
    DATA_TYPES,
    HEADER_FORMAT,
    HEADER_OFFSET,
    INSTRUMENTS,
    MAGIC,
)


def read_asd(path: Path | str) -> Dataset:
    """Read an ASD binary spectrum and its embedded calibration data."""
    path = Path(path)
    buffer = path.read_bytes()
    if len(buffer) < 484:
        raise FormatError("ASD file is shorter than its 484 byte header", format_name="asd")
    tag = buffer[:3]
    if tag not in MAGIC:
        raise FormatError("the file is not an ASD binary spectrum", format_name="asd")
    version = 1 if tag == b"ASD" else int(tag[2:3])

    header = struct.unpack_from(HEADER_FORMAT, buffer, HEADER_OFFSET)
    comments = header[0].split(b"\x00", 1)[0].decode("latin-1", errors="replace").strip()
    channels = int(header[16])
    if channels <= 0:
        raise FormatError("ASD header declares zero channels", format_name="asd")
    data_format = int(header[11])
    dtype = DATA_FORMATS.get(data_format, "<f8")
    start = float(header[9])
    step = float(header[10])
    wavelength = start + step * np.arange(channels, dtype=np.float64)

    offset = HEADER_OFFSET + struct.calcsize(HEADER_FORMAT)
    sample, offset = _read_array(buffer, offset, channels, dtype, "target spectrum")

    signals = [
        Signal(
            values=sample,
            dims=("x",),
            coords={"x": Axis(wavelength, unit="nm", label="wavelength")},
            role=ROLE_SAMPLE,
            name="sample",
        )
    ]
    calibration_names: list[str] = []

    if version >= 2:
        reference, offset = _read_reference(buffer, offset, channels, dtype)
        if reference is not None:
            signals.append(
                Signal(
                    values=reference,
                    dims=("x",),
                    coords={"x": Axis(wavelength, unit="nm", label="wavelength")},
                    role=ROLE_REFERENCE,
                    name="white_reference",
                )
            )

    if version >= 6:
        offset = _skip_classifier(buffer, offset)
        offset = _skip_dependents(buffer, offset)

    if version >= 7:
        calibration, offset = _read_calibration(buffer, offset, channels, dtype)
        for name, values in calibration:
            calibration_names.append(name)
            signals.append(
                Signal(
                    values=values,
                    dims=("x",),
                    coords={"x": Axis(wavelength, unit="nm", label="wavelength")},
                    role=ROLE_REFERENCE,
                    name=name,
                )
            )

    if step < 0:
        wavelength = wavelength[::-1].copy()
        signals = [_reverse_signal(signal) for signal in signals]

    metadata = Metadata()
    metadata["asd.version"] = version
    metadata["asd.comments"] = comments
    metadata["asd.channels"] = channels
    metadata["asd.data_type"] = DATA_TYPES.get(int(header[7]), str(header[7]))
    metadata["asd.program_version"] = _version(header[2])
    metadata["asd.file_version"] = _version(header[3])
    metadata["asd.integration_ms"] = int(header[19])
    metadata["asd.instrument"] = INSTRUMENTS.get(int(header[37]), str(header[37]))
    metadata["asd.serial"] = int(header[23])
    metadata["asd.wavelength_start"] = start
    metadata["asd.wavelength_step"] = step
    if calibration_names:
        metadata["asd.calibration_series"] = calibration_names

    provenance = Provenance(
        format_name="asd",
        producer="ASD FieldSpec",
        source_path=str(path),
        notes=(f"ASD revision {version}",),
    )
    return Dataset.from_signals(signals, metadata=metadata, provenance=provenance)


def _read_array(
    buffer: bytes, offset: int, count: int, dtype: str, label: str
) -> tuple[np.ndarray, int]:
    width = np.dtype(dtype).itemsize
    end = offset + count * width
    if end > len(buffer):
        raise FormatError(
            f"ASD {label} runs past the end of the file",
            offset=offset,
            format_name="asd",
        )
    values = np.frombuffer(buffer, dtype=dtype, count=count, offset=offset).astype(np.float64)
    return values, end


def _read_reference(
    buffer: bytes, offset: int, channels: int, dtype: str
) -> tuple[np.ndarray | None, int]:
    if offset + 2 > len(buffer):
        raise FormatError("truncated ASD reference flag", format_name="asd")
    has_reference = struct.unpack_from("<h", buffer, offset)[0] != 0
    offset += 2
    offset += 16  # reference time and spectrum time, two doubles
    _description, offset = _read_bstr(buffer, offset)
    if not has_reference:
        return None, offset
    return _read_array(buffer, offset, channels, dtype, "reference spectrum")


def _read_bstr(buffer: bytes, offset: int) -> tuple[str, int]:
    if offset + 2 > len(buffer):
        raise FormatError("truncated ASD byte string length", format_name="asd")
    length = struct.unpack_from("<h", buffer, offset)[0]
    offset += 2
    if length > 0:
        if offset + length > len(buffer):
            raise FormatError("truncated ASD byte string", format_name="asd")
        text = buffer[offset : offset + length].decode("utf-8", errors="replace")
        return text, offset + length
    return "", offset


def _skip_classifier(buffer: bytes, offset: int) -> int:
    offset += 2
    for _ in range(CLASSIFIER_FIELDS):
        _, offset = _read_bstr(buffer, offset)
    if offset + 2 > len(buffer):
        raise FormatError("truncated ASD classifier count", format_name="asd")
    count = struct.unpack_from("<H", buffer, offset)[0]
    offset += 2
    if count == 0:
        return offset + 2
    offset += 10
    constituent_format = "<d d d d d d d d d l d d"
    for _ in range(count):
        _, offset = _read_bstr(buffer, offset)
        _, offset = _read_bstr(buffer, offset)
        offset += struct.calcsize(constituent_format)
    return offset


def _skip_dependents(buffer: bytes, offset: int) -> int:
    offset += 2
    if offset + 2 > len(buffer):
        raise FormatError("truncated ASD dependent-variable count", format_name="asd")
    count = struct.unpack_from("<h", buffer, offset)[0]
    offset += 2
    if count <= 0:
        return offset + 4
    offset += 10
    for _ in range(count):
        _, offset = _read_bstr(buffer, offset)
    offset += 10 + 4 * count
    return offset


def _read_calibration(
    buffer: bytes, offset: int, channels: int, dtype: str
) -> tuple[list[tuple[str, np.ndarray]], int]:
    if offset >= len(buffer):
        return [], offset
    count = buffer[offset]
    offset += 1
    series: list[tuple[str, np.ndarray]] = []
    header_format = "<b 20s i h h"
    header_size = struct.calcsize(header_format)
    for _ in range(count):
        if offset + header_size > len(buffer):
            raise FormatError("truncated ASD calibration header", format_name="asd")
        kind, name, _integration, _gain1, _gain2 = struct.unpack_from(header_format, buffer, offset)
        offset += header_size
        label = name.split(b"\x00", 1)[0].decode("latin-1", errors="replace").strip()
        label = f"calibration_{CALIBRATION_TYPES.get(kind, 'unknown')}"
        values, offset = _read_array(buffer, offset, channels, dtype, f"calibration {label}")
        series.append((label, values))
    return series, offset


def _version(value: int) -> str:
    return f"{(value & 0xF0) >> 4}.{value & 0x0F}"


def _reverse_signal(signal: Signal) -> Signal:
    return Signal(
        values=signal.values[::-1].copy(),
        dims=signal.dims,
        coords={
            name: Axis(axis.values[::-1].copy(), unit=axis.unit, label=axis.label)
            for name, axis in signal.coords.items()
        },
        role=signal.role,
        name=signal.name,
        axis_dim=signal.axis_dim,
    )
