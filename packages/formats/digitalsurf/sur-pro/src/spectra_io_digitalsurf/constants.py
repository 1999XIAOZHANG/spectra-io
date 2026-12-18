"""Constants of the Digital Surf MountainsMap SUR/PRO container.

This file is the single source of truth for the object header this plugin
parses. See docs/formats/digitalsurf/sur-pro.md for confidence levels.
"""

from __future__ import annotations

#: File suffixes handled by the plugin.
EXTENSIONS = (".sur", ".pro")

#: The two container signatures. Both are exactly twelve ASCII bytes.
SIGNATURE_UNCOMPRESSED = b"DIGITAL SURF"
SIGNATURE_COMPRESSED = b"DSCOMPRESSED"
SIGNATURES = (SIGNATURE_UNCOMPRESSED, SIGNATURE_COMPRESSED)

#: Length of the signature prefix.
SIGNATURE_SIZE = 12

#: Point widths in bits and the signed little-endian integer they store.
POINT_DTYPES = {
    16: "<i2",
    32: "<i4",
}

#: Object type codes from the MountainsMap SDK.
OBJECT_TYPE_NAMES = {
    -1: "error",
    0: "unknown",
    1: "profile",
    2: "surface",
    3: "binary-image",
    4: "profile-series",
    5: "surface-series",
    6: "meridian-disc",
    7: "multilayer-profile",
    8: "multilayer-surface",
    9: "parallel-disc",
    10: "intensity-image",
    11: "intensity-surface",
    12: "rgb-image",
    13: "rgb-surface",
    14: "force-curve",
    15: "series-of-force-curves",
    16: "rgb-intensity-surface",
    17: "contour-profile",
    18: "series-of-rgb-images",
    20: "spectrum",
    21: "hyperspectral-map",
}

OBJECT_TYPE_PROFILE = 1
OBJECT_TYPE_SURFACE = 2
OBJECT_TYPE_PROFILE_SERIES = 4
OBJECT_TYPE_INTENSITY_IMAGE = 10
OBJECT_TYPE_SPECTRUM = 20
OBJECT_TYPE_HYPERSPECTRAL_MAP = 21

#: Object types this reader turns into a Dataset.
SUPPORTED_OBJECT_TYPES = (
    OBJECT_TYPE_PROFILE,
    OBJECT_TYPE_SURFACE,
    OBJECT_TYPE_PROFILE_SERIES,
    OBJECT_TYPE_INTENSITY_IMAGE,
    OBJECT_TYPE_SPECTRUM,
    OBJECT_TYPE_HYPERSPECTRAL_MAP,
)

#: A compressed payload is a directory of zlib streams. Real files use one
#: stream; the format allows a handful, so refuse absurd counts early.
MAX_COMPRESSED_STREAMS = 8

#: Fixed object header: every entry is (field name, kind). Kinds are
#: ``str:<n>`` (latin-1, NUL/space padded), ``i16``, ``u16``, ``i32``, ``u32``
#: and ``f32``, all little-endian. The order is the on-disk order.
HEADER_FIELDS: tuple[tuple[str, str], ...] = (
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

_KIND_SIZES = {
    "i16": 2,
    "u16": 2,
    "i32": 4,
    "u32": 4,
    "f32": 4,
}


def _field_size(kind: str) -> int:
    if kind.startswith("str:"):
        return int(kind.split(":", 1)[1])
    return _KIND_SIZES[kind]


#: The fixed header is followed by the comment, the private zone and points.
HEADER_SIZE = sum(_field_size(kind) for _, kind in HEADER_FIELDS)

#: Line prefix of a DigitalSurf comment section header.
COMMENT_SECTION_PREFIX = "$_"

#: Line prefix of a DigitalSurf comment key/value pair.
COMMENT_KEY_PREFIX = "$"
