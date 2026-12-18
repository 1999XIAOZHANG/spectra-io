"""Read Digital Surf MountainsMap SUR/PRO objects as spectra.

The container stores one or more objects. Each object begins with a fixed
512-byte header, followed by an optional comment, an optional private zone and
the point payload (raw signed integers or a directory of zlib streams).

The point payload is stored as integers. The physical value is
``(raw - z_min) * (z_spacing / z_unit_ratio) + z_offset``. A raw value of
``z_min - 2`` marks a non-measured point when the special-points flag is set.
"""

from __future__ import annotations

import zlib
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
    COMMENT_KEY_PREFIX,
    COMMENT_SECTION_PREFIX,
    HEADER_FIELDS,
    MAX_COMPRESSED_STREAMS,
    OBJECT_TYPE_HYPERSPECTRAL_MAP,
    OBJECT_TYPE_INTENSITY_IMAGE,
    OBJECT_TYPE_NAMES,
    OBJECT_TYPE_PROFILE,
    OBJECT_TYPE_PROFILE_SERIES,
    OBJECT_TYPE_SPECTRUM,
    OBJECT_TYPE_SURFACE,
    POINT_DTYPES,
    SIGNATURES,
)


def read_digitalsurf(path: Path | str) -> Dataset:
    """Read a ``.sur`` or ``.pro`` file into a Dataset."""
    path = Path(path)
    reader = ByteReader.from_path(path, format_name="digitalsurf")
    objects = [_read_object(reader)]
    signature = objects[0]["signature"]
    if signature not in {item.decode("ascii") for item in SIGNATURES}:
        raise FormatError(
            f"not a DigitalSurf container: signature {signature!r}",
            format_name="digitalsurf",
        )

    expected = max(int(objects[0]["number_of_objects"]), 1) * max(int(objects[0]["p_size"]), 1)
    while len(objects) < expected:
        if reader.remaining <= 0:
            raise FormatError(
                f"file declares {expected} objects but only {len(objects)} are present",
                format_name="digitalsurf",
            )
        objects.append(_read_object(reader))

    return _build_dataset(objects, source_path=str(path))


def _read_object(reader: ByteReader) -> dict[str, object]:
    """Read one fixed header, its comment/private zone and its point payload."""
    values: dict[str, object] = {}
    for name, kind in HEADER_FIELDS:
        if kind.startswith("str:"):
            size = int(kind.split(":", 1)[1])
            values[name] = reader.read(size).decode("latin-1").strip("\x00 \t\r\n")
        elif kind == "f32":
            values[name] = reader.unpack("<f")[0]
        elif kind == "i16":
            values[name] = reader.unpack("<h")[0]
        elif kind == "u16":
            values[name] = reader.unpack("<H")[0]
        elif kind == "i32":
            values[name] = reader.unpack("<i")[0]
        elif kind == "u32":
            values[name] = reader.unpack("<I")[0]
        else:  # pragma: no cover - guarded by the constants table
            raise FormatError(f"unknown header field kind {kind!r}", format_name="digitalsurf")

    comment_size = int(values["comment_size"])
    private_size = int(values["private_size"])
    if comment_size < 0 or private_size < 0:
        raise FormatError("negative comment or private-zone size", format_name="digitalsurf")
    values["comment"] = reader.read(comment_size).decode("latin-1").rstrip("\x00")
    values["private_zone"] = reader.read(private_size)
    values["points"] = _read_points(reader, values)
    return values


def _read_points(reader: ByteReader, values: dict[str, object]) -> np.ndarray:
    """Read and rescale the point payload of one object."""
    point_bits = int(values["size_of_points"])
    try:
        dtype = POINT_DTYPES[point_bits]
    except KeyError:
        raise FormatError(
            f"unsupported point size {point_bits} bits", format_name="digitalsurf"
        ) from None

    if values["signature"] == "DSCOMPRESSED":
        raw_bytes = _read_compressed_streams(reader)
    else:
        count = int(values["total_points"]) * max(int(values["w_size"]), 1)
        if count < 0:
            raise FormatError("negative point count", format_name="digitalsurf")
        raw_bytes = reader.read(count * np.dtype(dtype).itemsize)

    raw = np.frombuffer(raw_bytes, dtype=dtype).astype(np.float64)
    ratio = float(values["z_unit_ratio"]) or 1.0
    scale = float(values["z_spacing"]) / ratio
    offset = float(values["z_offset"])
    points = (raw - float(values["z_min"])) * scale + offset
    if int(values["special_points"]) == 1:
        points[raw == float(values["z_min"]) - 2.0] = np.nan
    return points


def _read_compressed_streams(reader: ByteReader) -> bytes:
    """Read the stream directory and inflate every stream in order."""
    stream_count = reader.unpack("<I")[0]
    if not 1 <= stream_count <= MAX_COMPRESSED_STREAMS:
        raise FormatError(
            f"invalid compressed stream count {stream_count}", format_name="digitalsurf"
        )
    lengths: list[tuple[int, int]] = []
    for _ in range(stream_count):
        lengths.append((reader.unpack("<I")[0], reader.unpack("<I")[0]))

    chunks: list[bytes] = []
    for raw_length, zip_length in lengths:
        try:
            chunk = zlib.decompress(reader.read(zip_length))
        except zlib.error as exc:
            raise FormatError(
                f"cannot inflate DigitalSurf stream: {exc}", format_name="digitalsurf"
            ) from exc
        if len(chunk) != raw_length:
            raise FormatError(
                f"stream declares {raw_length} bytes but inflates to {len(chunk)}",
                format_name="digitalsurf",
            )
        chunks.append(chunk)
    return b"".join(chunks)


def _build_dataset(objects: list[dict[str, object]], *, source_path: str) -> Dataset:
    first = objects[0]
    type_code = int(first["object_type"])
    type_name = OBJECT_TYPE_NAMES.get(type_code, "unknown")

    if type_code == OBJECT_TYPE_SPECTRUM:
        signal = _spectrum_signal(first)
    elif type_code == OBJECT_TYPE_HYPERSPECTRAL_MAP:
        signal = _hyperspectral_signal(first)
    elif type_code in (OBJECT_TYPE_SURFACE, OBJECT_TYPE_INTENSITY_IMAGE):
        signal = _surface_signal(first)
    elif type_code == OBJECT_TYPE_PROFILE:
        signal = _profile_signal(first)
    elif type_code == OBJECT_TYPE_PROFILE_SERIES:
        signal = _profile_series_signal(objects)
    else:
        raise FormatError(
            f"DigitalSurf object type {type_name!r} is not supported by this reader",
            format_name="digitalsurf",
        )

    metadata = Metadata(
        {
            "digitalsurf.object_type": type_name,
            "digitalsurf.object_name": first["object_name"],
            "digitalsurf.operator_name": first["operator_name"],
            "digitalsurf.signature": first["signature"],
            "digitalsurf.version": first["version"],
            "digitalsurf.number_of_objects": first["number_of_objects"],
            "digitalsurf.number_of_channels": first["p_size"],
            "digitalsurf.size_of_points": first["size_of_points"],
            "digitalsurf.x_axis": {
                "name": first["x_axis_name"],
                "unit": first["x_step_unit"] or first["x_length_unit"],
                "spacing": first["x_spacing"],
                "offset": first["x_offset"],
            },
            "digitalsurf.y_axis": {
                "name": first["y_axis_name"],
                "unit": first["y_step_unit"] or first["y_length_unit"],
                "spacing": first["y_spacing"],
                "offset": first["y_offset"],
            },
            "digitalsurf.z_axis": {
                "name": first["z_axis_name"],
                "unit": first["z_step_unit"] or first["z_length_unit"],
                "spacing": first["z_spacing"],
                "offset": first["z_offset"],
            },
            "digitalsurf.t_axis": {
                "name": first["t_axis_name"],
                "unit": first["t_step_unit"],
                "spacing": first["t_spacing"],
                "offset": first["t_offset"],
            },
            "digitalsurf.comment": parse_comment(str(first["comment"])),
            "digitalsurf.date": _date(first),
        }
    )
    notes = ["points are rescaled with z_min, z_spacing, z_unit_ratio and z_offset"]
    if type_code in (OBJECT_TYPE_SURFACE, OBJECT_TYPE_INTENSITY_IMAGE):
        notes.append("axis is spatial, not spectral")
    provenance = Provenance(
        format_name="digitalsurf",
        producer="Digital Surf",
        source_path=source_path,
        spec_revision="MountainsMap SUR/PRO object header",
        notes=tuple(notes),
    )
    return Dataset(signals=(signal,), metadata=metadata, provenance=provenance)


def _axis(size: int, spacing: float, offset: float, unit: str, label: str) -> tuple[Axis, bool]:
    """Build a linear axis and report whether it had to be reversed."""
    values = float(offset) + float(spacing) * np.arange(size, dtype=np.float64)
    descending = size > 1 and values[0] > values[-1]
    if descending:
        values = values[::-1]
    return Axis(values, unit=unit or None, label=label or None), descending


def _spectrum_signal(first: dict[str, object]) -> Signal:
    n_points = int(first["number_of_points"])
    n_lines = int(first["number_of_lines"])
    points: np.ndarray = first["points"]  # type: ignore[assignment]
    if n_points <= 0 or n_lines <= 0:
        raise FormatError("spectrum has an empty point grid", format_name="digitalsurf")
    if points.size != n_points * n_lines:
        raise FormatError(
            f"spectrum declares {n_points}x{n_lines} points but stores {points.size}",
            format_name="digitalsurf",
        )
    values = points.reshape(n_lines, n_points)
    x, reverse = _axis(
        n_points,
        float(first["x_spacing"]),
        float(first["x_offset"]),
        str(first["x_step_unit"] or first["x_length_unit"]),
        str(first["x_axis_name"]),
    )
    if reverse:
        values = values[:, ::-1]
    name = str(first["object_name"]) or None
    if n_lines == 1:
        return Signal(
            values=values[0],
            dims=("x",),
            coords={"x": x},
            axis_dim="x",
            name=name,
            role=ROLE_SAMPLE,
        )
    series = Axis(np.arange(n_lines, dtype=np.float64), label="series")
    return Signal(
        values=values.T,
        dims=("x", "series"),
        coords={"x": x, "series": series},
        axis_dim="x",
        name=name,
        role=ROLE_SAMPLE,
    )


def _hyperspectral_signal(first: dict[str, object]) -> Signal:
    n_points = int(first["number_of_points"])
    n_lines = int(first["number_of_lines"])
    w_size = max(int(first["w_size"]), 1)
    points: np.ndarray = first["points"]  # type: ignore[assignment]
    if points.size != n_points * n_lines * w_size:
        raise FormatError(
            f"hyperspectral map declares {n_points}x{n_lines}x{w_size} points "
            f"but stores {points.size}",
            format_name="digitalsurf",
        )
    cube = points.reshape(n_lines, n_points, w_size).transpose(2, 1, 0)
    wavelength, reverse = _axis(
        w_size,
        float(first["t_spacing"]) or 1.0,
        float(first["t_offset"]),
        str(first["t_step_unit"]),
        str(first["t_axis_name"]),
    )
    if reverse:
        cube = cube[::-1]
    x, reverse_x = _axis(
        n_points,
        float(first["x_spacing"]),
        float(first["x_offset"]),
        str(first["x_step_unit"] or first["x_length_unit"]),
        str(first["x_axis_name"]),
    )
    if reverse_x:
        cube = cube[:, ::-1, :]
    y, reverse_y = _axis(
        n_lines,
        float(first["y_spacing"]),
        float(first["y_offset"]),
        str(first["y_step_unit"] or first["y_length_unit"]),
        str(first["y_axis_name"]),
    )
    if reverse_y:
        cube = cube[:, :, ::-1]
    return Signal(
        values=cube,
        dims=("wavelength", "x", "y"),
        coords={"wavelength": wavelength, "x": x, "y": y},
        axis_dim="wavelength",
        name=str(first["object_name"]) or None,
        role=ROLE_SAMPLE,
    )


def _surface_signal(first: dict[str, object]) -> Signal:
    n_points = int(first["number_of_points"])
    n_lines = int(first["number_of_lines"])
    points: np.ndarray = first["points"]  # type: ignore[assignment]
    if points.size != n_points * n_lines:
        raise FormatError(
            f"surface declares {n_points}x{n_lines} points but stores {points.size}",
            format_name="digitalsurf",
        )
    values = points.reshape(n_lines, n_points)
    x, reverse_x = _axis(
        n_points,
        float(first["x_spacing"]),
        float(first["x_offset"]),
        str(first["x_step_unit"] or first["x_length_unit"]),
        str(first["x_axis_name"]),
    )
    y, reverse_y = _axis(
        n_lines,
        float(first["y_spacing"]),
        float(first["y_offset"]),
        str(first["y_step_unit"] or first["y_length_unit"]),
        str(first["y_axis_name"]),
    )
    if reverse_x:
        values = values[:, ::-1]
    if reverse_y:
        values = values[::-1, :]
    return Signal(
        values=values.T,
        dims=("x", "y"),
        coords={"x": x, "y": y},
        axis_dim="x",
        name=str(first["object_name"]) or None,
        role=ROLE_SAMPLE,
    )


def _profile_signal(first: dict[str, object]) -> Signal:
    n_points = int(first["number_of_points"])
    points: np.ndarray = first["points"]  # type: ignore[assignment]
    if points.size != n_points:
        raise FormatError(
            f"profile declares {n_points} points but stores {points.size}",
            format_name="digitalsurf",
        )
    x, reverse = _axis(
        n_points,
        float(first["x_spacing"]),
        float(first["x_offset"]),
        str(first["x_step_unit"] or first["x_length_unit"]),
        str(first["x_axis_name"]),
    )
    values = points[::-1] if reverse else points
    return Signal(
        values=values,
        dims=("x",),
        coords={"x": x},
        axis_dim="x",
        name=str(first["object_name"]) or None,
        role=ROLE_SAMPLE,
    )


def _profile_series_signal(objects: list[dict[str, object]]) -> Signal:
    first = objects[0]
    n_points = int(first["number_of_points"])
    columns = []
    for item in objects:
        points: np.ndarray = item["points"]  # type: ignore[assignment]
        if points.size != n_points:
            raise FormatError(
                "profile series objects do not share the same point count",
                format_name="digitalsurf",
            )
        columns.append(points)
    values = np.column_stack(columns)
    x, reverse = _axis(
        n_points,
        float(first["x_spacing"]),
        float(first["x_offset"]),
        str(first["x_step_unit"] or first["x_length_unit"]),
        str(first["x_axis_name"]),
    )
    if reverse:
        values = values[::-1, :]
    series, _ = _axis(
        len(objects),
        float(first["t_spacing"]) or 1.0,
        float(first["t_offset"]),
        str(first["t_step_unit"]),
        str(first["t_axis_name"]) or "series",
    )
    return Signal(
        values=values,
        dims=("x", "series"),
        coords={"x": x, "series": series},
        axis_dim="x",
        name=str(first["object_name"]) or None,
        role=ROLE_SAMPLE,
    )


def _date(first: dict[str, object]) -> str | None:
    year = int(first["year"])
    month = int(first["month"])
    day = int(first["day"])
    if not (year and month and day):
        return None
    return f"{year:04d}-{month:02d}-{day:02d}"


def parse_comment(text: str) -> dict[str, dict[str, object]]:
    """Parse the ``$_Section`` / ``$Key=Value`` comment block.

    Lines that do not start with the prefix are ignored, so free-form text is
    preserved only in the raw comment metadata.
    """
    sections: dict[str, dict[str, object]] = {}
    current = "UNTITLED"
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith(COMMENT_SECTION_PREFIX):
            current = line[len(COMMENT_SECTION_PREFIX) :].strip() or "UNTITLED"
            sections.setdefault(current, {})
            continue
        if not line.startswith(COMMENT_KEY_PREFIX):
            continue
        key, _, raw = line[len(COMMENT_KEY_PREFIX) :].partition("=")
        sections.setdefault(current, {})[key.strip()] = _coerce(raw.strip())
    return sections


def _coerce(text: str) -> object:
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        return text
