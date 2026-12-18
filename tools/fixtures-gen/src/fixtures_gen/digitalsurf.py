"""Deterministic Digital Surf SUR/PRO fixture generator.

The byte layout mirrors the object header parsed by
``spectra_io_digitalsurf.constants``. It is duplicated here on purpose so the
fixture generator stays independent of the plugin package.
"""

from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path

_FIELDS = (
    ("signature", "str:12"),
    ("format", "i16"),
    ("number_of_objects", "u16"),
    ("version", "i16"),
    ("object_type", "i16"),
    ("object_name", "str:30"),
    ("operator_name", "str:30"),
    ("p_size", "i16"),
    ("acquisition_type", "i16"),
    ("range_type", "i16"),
    ("special_points", "i16"),
    ("absolute", "i16"),
    ("gauge_resolution", "f32"),
    ("w_size", "u32"),
    ("size_of_points", "i16"),
    ("z_min", "i32"),
    ("z_max", "i32"),
    ("number_of_points", "i32"),
    ("number_of_lines", "i32"),
    ("total_points", "i32"),
    ("x_spacing", "f32"),
    ("y_spacing", "f32"),
    ("z_spacing", "f32"),
    ("x_axis_name", "str:16"),
    ("y_axis_name", "str:16"),
    ("z_axis_name", "str:16"),
    ("x_step_unit", "str:16"),
    ("y_step_unit", "str:16"),
    ("z_step_unit", "str:16"),
    ("x_length_unit", "str:16"),
    ("y_length_unit", "str:16"),
    ("z_length_unit", "str:16"),
    ("x_unit_ratio", "f32"),
    ("y_unit_ratio", "f32"),
    ("z_unit_ratio", "f32"),
    ("imprint", "i16"),
    ("inverted", "i16"),
    ("levelled", "i16"),
    ("obsolete_bytes_1", "str:12"),
    ("seconds", "i16"),
    ("minutes", "i16"),
    ("hours", "i16"),
    ("day", "i16"),
    ("month", "i16"),
    ("year", "i16"),
    ("day_of_week", "i16"),
    ("measurement_duration", "f32"),
    ("compressed_data_size", "u32"),
    ("obsolete_bytes_2", "str:6"),
    ("comment_size", "i16"),
    ("private_size", "i16"),
    ("client_zone", "str:128"),
    ("x_offset", "f32"),
    ("y_offset", "f32"),
    ("z_offset", "f32"),
    ("t_spacing", "f32"),
    ("t_offset", "f32"),
    ("t_axis_name", "str:13"),
    ("t_step_unit", "str:13"),
)

_DEFAULTS: dict[str, object] = {
    "signature": "DIGITAL SURF",
    "format": 0,
    "number_of_objects": 1,
    "version": 1,
    "object_type": 20,
    "object_name": "synthetic spectrum",
    "operator_name": "spectra-io",
    "p_size": 1,
    "acquisition_type": 0,
    "range_type": 0,
    "special_points": 0,
    "absolute": 0,
    "gauge_resolution": 0.0,
    "w_size": 0,
    "size_of_points": 16,
    "z_min": 0,
    "z_max": 0,
    "number_of_points": 1,
    "number_of_lines": 1,
    "total_points": 1,
    "x_spacing": 1.0,
    "y_spacing": 1.0,
    "z_spacing": 0.001,
    "x_axis_name": "X",
    "y_axis_name": "Y",
    "z_axis_name": "Z",
    "x_step_unit": "um",
    "y_step_unit": "um",
    "z_step_unit": "a.u.",
    "x_length_unit": "um",
    "y_length_unit": "um",
    "z_length_unit": "a.u.",
    "x_unit_ratio": 1.0,
    "y_unit_ratio": 1.0,
    "z_unit_ratio": 1.0,
    "imprint": 0,
    "inverted": 0,
    "levelled": 0,
    "obsolete_bytes_1": "",
    "seconds": 0,
    "minutes": 0,
    "hours": 0,
    "day": 1,
    "month": 1,
    "year": 2024,
    "day_of_week": 0,
    "measurement_duration": 0.0,
    "compressed_data_size": 0,
    "obsolete_bytes_2": "",
    "comment_size": 0,
    "private_size": 0,
    "client_zone": "",
    "x_offset": 0.0,
    "y_offset": 0.0,
    "z_offset": 0.0,
    "t_spacing": 0.0,
    "t_offset": 0.0,
    "t_axis_name": "T",
    "t_step_unit": "a.u.",
}


def _pack_header(fields: dict[str, object]) -> bytes:
    out = bytearray()
    for name, kind in _FIELDS:
        value = fields[name]
        if kind.startswith("str:"):
            size = int(kind.split(":", 1)[1])
            raw = value.encode("latin-1") if isinstance(value, str) else bytes(value)
            out += raw[:size].ljust(size, b"\x00")
        elif kind == "f32":
            out += struct.pack("<f", float(value))
        elif kind == "i16":
            out += struct.pack("<h", int(value))
        elif kind == "u16":
            out += struct.pack("<H", int(value))
        elif kind == "i32":
            out += struct.pack("<i", int(value))
        elif kind == "u32":
            out += struct.pack("<I", int(value))
        else:  # pragma: no cover - fixed table
            raise ValueError(kind)
    if len(out) != 512:  # pragma: no cover - guards the table above
        raise ValueError(f"header is {len(out)} bytes, expected 512")
    return bytes(out)


def _quantize(values, *, z_min: int, z_spacing: float) -> bytes:
    raw = [int(round((float(value) - 0.0) / z_spacing)) + z_min for value in values]
    return struct.pack(f"<{len(raw)}h", *raw)


def _compress(raw: bytes) -> bytes:
    zipped = zlib.compress(raw)
    return struct.pack("<I", 1) + struct.pack("<II", len(raw), len(zipped)) + zipped


def _spectrum_values(points: int, series: int) -> list[float]:
    values = []
    for index in range(series):
        center = 400.0 + 20.0 * points * (0.35 + 0.25 * index)
        for point in range(points):
            x = 400.0 + 2.0 * point
            values.append(round(math.exp(-(((x - center) / 40.0) ** 2)), 6))
    return values


def build_sur_spectrum(
    *,
    points: int = 32,
    series: int = 1,
    compressed: bool = False,
    comment: str = "$_Synthetic\n$Operator=spectra-io\n",
) -> bytes:
    """Build a ``_SPECTRUM`` object (one or several spectra)."""
    raw_values = _spectrum_values(points, series)
    z_spacing = 0.001
    payload = _quantize(raw_values, z_min=0, z_spacing=z_spacing)
    z_max = int(round(max(raw_values) / z_spacing))
    fields = dict(_DEFAULTS)
    fields.update(
        {
            "signature": "DSCOMPRESSED" if compressed else "DIGITAL SURF",
            "object_type": 20,
            "number_of_points": points,
            "number_of_lines": series,
            "total_points": points * series,
            "w_size": 1,
            "size_of_points": 16,
            "z_min": 0,
            "z_max": z_max,
            "z_spacing": z_spacing,
            "z_step_unit": "absorbance",
            "z_length_unit": "absorbance",
            "x_axis_name": "Wavelength",
            "x_step_unit": "nm",
            "x_length_unit": "nm",
            "x_spacing": 2.0,
            "x_offset": 400.0,
            "comment_size": len(comment.encode("latin-1")),
        }
    )
    if compressed:
        body = _compress(payload)
        fields["compressed_data_size"] = len(body)
    else:
        body = payload
    return _pack_header(fields) + comment.encode("latin-1") + body


def build_sur_hypcard(
    *,
    points: int = 8,
    lines: int = 4,
    bands: int = 16,
    compressed: bool = True,
    t_spacing: float = 10.0,
    t_offset: float = 500.0,
    descending_bands: bool = False,
) -> bytes:
    """Build a ``_HYPCARD`` hyperspectral map."""
    values = []
    for line in range(lines):
        for point in range(points):
            center = 0.3 + 0.4 * ((line + point) % 4) / 3.0
            for band in range(bands):
                position = band / max(bands - 1, 1)
                values.append(round(math.exp(-(((position - center) / 0.2) ** 2)), 6))
    z_spacing = 0.001
    payload = _quantize(values, z_min=0, z_spacing=z_spacing)
    fields = dict(_DEFAULTS)
    fields.update(
        {
            "signature": "DSCOMPRESSED" if compressed else "DIGITAL SURF",
            "object_type": 21,
            "object_name": "synthetic hyperspectral map",
            "number_of_points": points,
            "number_of_lines": lines,
            "total_points": points * lines,
            "w_size": bands,
            "size_of_points": 16,
            "z_spacing": z_spacing,
            "z_step_unit": "counts",
            "z_length_unit": "counts",
            "x_axis_name": "X",
            "x_step_unit": "um",
            "x_length_unit": "um",
            "x_spacing": 1.0,
            "x_offset": 0.0,
            "y_axis_name": "Y",
            "y_step_unit": "um",
            "y_length_unit": "um",
            "y_spacing": 1.0,
            "y_offset": 0.0,
            "t_axis_name": "Wavelength",
            "t_step_unit": "nm",
            "t_spacing": -abs(t_spacing) if descending_bands else abs(t_spacing),
            "t_offset": t_offset,
        }
    )
    body = _compress(payload) if compressed else payload
    if compressed:
        fields["compressed_data_size"] = len(body)
    return _pack_header(fields) + body


def build_sur_surface(*, points: int = 12, lines: int = 5) -> bytes:
    """Build a ``_SURFACE`` height map."""
    values = []
    for line in range(lines):
        for point in range(points):
            values.append(round(1.0 + 0.5 * math.sin(line) * math.cos(point), 6))
    z_spacing = 0.01
    payload = _quantize(values, z_min=0, z_spacing=z_spacing)
    fields = dict(_DEFAULTS)
    fields.update(
        {
            "object_type": 2,
            "object_name": "synthetic surface",
            "number_of_points": points,
            "number_of_lines": lines,
            "total_points": points * lines,
            "w_size": 0,
            "z_spacing": z_spacing,
            "z_step_unit": "um",
            "z_length_unit": "um",
            "x_axis_name": "X",
            "x_step_unit": "um",
            "x_length_unit": "um",
            "x_spacing": 2.0,
            "x_offset": 0.0,
            "y_axis_name": "Y",
            "y_step_unit": "um",
            "y_length_unit": "um",
            "y_spacing": 3.0,
            "y_offset": 0.0,
        }
    )
    return _pack_header(fields) + payload


def generate_digitalsurf(path: Path | str) -> None:
    """Write a deterministic ``_SPECTRUM`` SUR fixture."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(build_sur_spectrum(points=32, series=1))
