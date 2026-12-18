"""Read Hamamatsu HPD-TA / HiPic ITEX ``.img`` streak images.

An ITEX image is a 64-byte little-endian header, a text comment block and an
unsigned integer payload of ``width * height`` points. Calibration tables are
stored outside the header and referenced from the comment as
``#<byte offset>,<float32 count>``.

The result is a two-dimensional signal: ``x`` is the wavelength (or pixel)
axis and ``y`` is acquisition time (or the vertical detector position).
"""

from __future__ import annotations

import struct
from pathlib import Path

import numpy as np
from spectra_io import (
    ROLE_SAMPLE,
    Axis,
    Dataset,
    FormatError,
    Metadata,
    Provenance,
    Signal,
)
from spectra_io.binary import ByteReader

from .constants import (
    ACQUISITION_SECTION,
    APPLICATION_SECTION,
    CALIBRATION_DTYPE,
    CALIBRATION_PREFIX,
    FILE_TYPE_COMPRESSED,
    FILE_TYPE_DTYPES,
    HEADER_SIZE,
    HEADER_STRUCT,
    INSTRUMENT_MODEL_PATH,
    MAGIC,
    SCALING_KEYS,
    SCALING_SECTION,
    SCALING_TYPE_INDEX,
    SCALING_TYPE_TABLE,
    STREAK_SECTION,
    UNIT_ALIASES,
)


def read_hamamatsu(path: Path | str) -> Dataset:
    """Read a Hamamatsu ``.img`` file into a Dataset."""
    path = Path(path)
    reader = ByteReader.from_path(path, format_name="hamamatsu-img")
    header = _read_header(reader)
    comment_bytes = reader.read(header["comment_length"])
    comment = comment_bytes.decode("utf-8", errors="replace")

    file_type = header["file_type"]
    if file_type == FILE_TYPE_COMPRESSED:
        raise FormatError(
            "the compressed ITEX variant is not supported",
            offset=12,
            format_name="hamamatsu-img",
        )
    try:
        dtype = FILE_TYPE_DTYPES[file_type]
    except KeyError:
        raise FormatError(
            f"unknown ITEX file type {file_type}", offset=12, format_name="hamamatsu-img"
        ) from None

    width = header["width"]
    height = header["height"]
    if width <= 0 or height <= 0:
        raise FormatError(f"invalid ITEX image size {width}x{height}", format_name="hamamatsu-img")
    payload = reader.array(dtype, width * height)

    sections = parse_comment(comment)
    scaling = sections.get(SCALING_SECTION, {})
    x_axis = _build_axis(
        scaling,
        axis="x",
        size=width,
        path=path,
        fallback_label="Wavelength",
        fallback_unit="px",
    )
    y_axis = _build_axis(
        scaling,
        axis="y",
        size=height,
        path=path,
        fallback_label="Vertical CCD Position",
        fallback_unit="px",
    )

    values = payload.reshape(height, width).T.astype(np.float64)
    if x_axis.size > 1 and x_axis.values[0] > x_axis.values[-1]:
        values = values[::-1, :]
        x_axis = Axis(x_axis.values[::-1], unit=x_axis.unit, label=x_axis.label)

    signal = Signal(
        values=values,
        dims=("x", "y"),
        coords={"x": x_axis, "y": y_axis},
        axis_dim="x",
        name=_signal_name(sections),
        role=ROLE_SAMPLE,
    )

    metadata = Metadata(
        {
            "hamamatsu.header": header,
            "hamamatsu.comment": sections,
            "hamamatsu.image_width": width,
            "hamamatsu.image_height": height,
            "hamamatsu.file_type": file_type,
            "hamamatsu.images_in_channel": header["images_in_channel"],
            "hamamatsu.additional_channels": header["additional_channels"],
            "hamamatsu.channel_number": header["channel_number"],
        }
    )
    model = sections.get(STREAK_SECTION, {}).get("DeviceName")
    if model:
        metadata[INSTRUMENT_MODEL_PATH] = model

    provenance = Provenance(
        format_name="hamamatsu-img",
        producer="Hamamatsu",
        source_path=str(path),
        spec_revision="ITEX / HPD-TA",
        notes=(
            "two-dimensional streak-camera image",
            "x is the wavelength or pixel axis; y is time or detector position",
        ),
    )
    return Dataset(signals=(signal,), metadata=metadata, provenance=provenance)


def _read_header(reader: ByteReader) -> dict[str, object]:
    raw = reader.read(HEADER_SIZE)
    (
        magic,
        comment_length,
        width,
        height,
        offset_x,
        offset_y,
        file_type,
        images_in_channel,
        additional_channels,
        channel_number,
        timestamp,
        marker,
        additional_info,
    ) = struct.unpack(HEADER_STRUCT, raw)
    if magic != MAGIC:
        raise FormatError(
            "not an ITEX image: missing IM signature",
            offset=0,
            format_name="hamamatsu-img",
        )
    return {
        "magic": magic.decode("ascii"),
        "comment_length": int(comment_length),
        "width": int(width),
        "height": int(height),
        "offset_x": int(offset_x),
        "offset_y": int(offset_y),
        "file_type": int(file_type),
        "images_in_channel": int(images_in_channel),
        "additional_channels": int(additional_channels),
        "channel_number": int(channel_number),
        "timestamp": float(timestamp),
        "marker": marker.decode("latin-1").rstrip("\x00"),
        "additional_info": additional_info.decode("latin-1").rstrip("\x00"),
    }


def parse_comment(text: str) -> dict[str, dict[str, str]]:
    """Parse the HPD-TA comment block into ``{section: {key: value}}``.

    Sections are introduced by ``[Name]`` and entries are ``key=value`` pairs
    separated by commas. Double-quoted values may contain commas.
    """
    sections: dict[str, dict[str, str]] = {}
    position = 0
    length = len(text)
    while position < length:
        start = text.find("[", position)
        if start == -1:
            break
        end = text.find("]", start + 1)
        if end == -1:
            break
        name = text[start + 1 : end].strip()
        next_start = text.find("[", end + 1)
        body = text[end + 1 : next_start if next_start != -1 else length]
        entries: dict[str, str] = {}
        for item in _split_entries(body):
            key, separator, value = item.partition("=")
            if not separator:
                continue
            entries[key.strip()] = _unquote(value.strip())
        sections[name] = entries
        position = next_start if next_start != -1 else length
    return sections


def _split_entries(body: str) -> list[str]:
    entries: list[str] = []
    buffer: list[str] = []
    quoted = False
    for character in body:
        if character == '"':
            quoted = not quoted
            buffer.append(character)
        elif character == "," and not quoted:
            entries.append("".join(buffer).strip())
            buffer = []
        else:
            buffer.append(character)
    tail = "".join(buffer).strip()
    if tail:
        entries.append(tail)
    return entries


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == '"' and value[-1] == '"':
        return value[1:-1]
    return value


def _build_axis(
    scaling: dict[str, str],
    *,
    axis: str,
    size: int,
    path: Path,
    fallback_label: str,
    fallback_unit: str,
) -> Axis:
    type_key = SCALING_KEYS[f"{axis}_type"]
    unit_key = SCALING_KEYS[f"{axis}_unit"]
    file_key = SCALING_KEYS[f"{axis}_file"]
    try:
        scaling_type = int(scaling.get(type_key, str(SCALING_TYPE_INDEX)))
    except ValueError:
        scaling_type = SCALING_TYPE_INDEX

    if scaling_type == SCALING_TYPE_TABLE and scaling.get(file_key):
        values = _read_calibration_table(path, scaling[file_key])
        if values.size != size:
            raise FormatError(
                f"{axis} calibration has {values.size} points, expected {size}",
                format_name="hamamatsu-img",
            )
        unit = _normalise_unit(scaling.get(unit_key, ""))
        return Axis(values, unit=unit, label=fallback_label)

    if scaling_type == SCALING_TYPE_TABLE:
        # A table type without an address cannot be calibrated; keep pixel
        # indices rather than mislabelling them with the declared unit.
        return Axis(np.arange(size, dtype=np.float64), unit="px", label=fallback_label)
    unit = _normalise_unit(scaling.get(unit_key, fallback_unit)) or fallback_unit
    return Axis(
        np.arange(size, dtype=np.float64),
        unit=unit,
        label=fallback_label,
    )


def _read_calibration_table(path: Path, address: str) -> np.ndarray:
    text = address.strip()
    if not text.startswith(CALIBRATION_PREFIX):
        raise FormatError(f"invalid calibration address {address!r}", format_name="hamamatsu-img")
    try:
        offset_text, count_text = text[len(CALIBRATION_PREFIX) :].split(",", 1)
        offset = int(offset_text)
        count = int(count_text)
    except ValueError:
        raise FormatError(
            f"invalid calibration address {address!r}", format_name="hamamatsu-img"
        ) from None
    if offset < 0 or count <= 0:
        raise FormatError(f"invalid calibration address {address!r}", format_name="hamamatsu-img")
    itemsize = np.dtype(CALIBRATION_DTYPE).itemsize
    with open(path, "rb") as handle:
        handle.seek(offset)
        raw = handle.read(count * itemsize)
    if len(raw) != count * itemsize:
        raise FormatError(
            f"calibration table at {offset} is truncated", format_name="hamamatsu-img"
        )
    return np.frombuffer(raw, dtype=CALIBRATION_DTYPE).astype(np.float64)


def _normalise_unit(unit: str) -> str:
    cleaned = unit.strip()
    return UNIT_ALIASES.get(cleaned.lower(), cleaned)


def _signal_name(sections: dict[str, dict[str, str]]) -> str | None:
    label = sections.get(ACQUISITION_SECTION, {}).get("ZAxisLabel")
    if label:
        return str(label)
    title = sections.get(APPLICATION_SECTION, {}).get("Title")
    return str(title) if title else None
