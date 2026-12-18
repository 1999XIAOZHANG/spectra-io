"""Constants of the Hamamatsu HPD-TA / HiPic ITEX image format.

The layout follows the ITEX header convention used by HPD-TA and HiPic, as
described by the public HPD-TA documentation. See
docs/formats/hamamatsu/img.md for confidence levels.
"""

from __future__ import annotations

#: Extension and the two leading bytes every ITEX image starts with.
EXTENSIONS = (".img",)
MAGIC = b"IM"

#: The fixed header is 64 bytes; the comment block and the payload follow it.
HEADER_SIZE = 64

#: ``struct`` layout of the fixed header (little-endian, no padding).
#: magic[2], comment_length u16, width i16, height i16, offset_x i16,
#: offset_y i16, file_type i16, images_in_channel i32, channels i16,
#: channel_number i16, timestamp f64, marker[4], additional_info[30].
HEADER_STRUCT = "<2sHhhhhhihhd4s30s"

#: ITEX file types.
FILE_TYPE_8BIT = 0
FILE_TYPE_COMPRESSED = 1
FILE_TYPE_16BIT = 2
FILE_TYPE_32BIT = 3

#: Point types keyed by the header file type.
FILE_TYPE_DTYPES = {
    FILE_TYPE_8BIT: "<u1",
    FILE_TYPE_16BIT: "<u2",
    FILE_TYPE_32BIT: "<u4",
}

#: Scaling types: 1 = pixel index, 2 = calibration table.
SCALING_TYPE_INDEX = 1
SCALING_TYPE_TABLE = 2

#: Calibration tables are referenced as ``#<byte offset>,<float32 count>``.
CALIBRATION_PREFIX = "#"
CALIBRATION_DTYPE = "<f4"

#: Comment sections and keys this reader understands.
APPLICATION_SECTION = "Application"
SCALING_SECTION = "Scaling"
ACQUISITION_SECTION = "Acquisition"
STREAK_SECTION = "Streak camera"
SCALING_KEYS = {
    "x_type": "ScalingXType",
    "x_unit": "ScalingXUnit",
    "x_file": "ScalingXScalingFile",
    "y_type": "ScalingYType",
    "y_unit": "ScalingYUnit",
    "y_file": "ScalingYScalingFile",
}

#: Unit spellings normalised to the data model conventions.
UNIT_ALIASES = {
    "us": "µs",
    "µs": "µs",
    "microsecond": "µs",
    "microseconds": "µs",
    "ns": "ns",
    "ps": "ps",
}

#: Metadata keys promoted from the comment sections.
INSTRUMENT_MODEL_PATH = "acq.instrument.model"
