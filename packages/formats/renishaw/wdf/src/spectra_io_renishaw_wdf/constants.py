"""Constants of the Renishaw WiRE .wdf format.

A .wdf file is a chain of named blocks. The first block is the fixed 512 byte
file header, the others carry the payload.
"""

from __future__ import annotations

#: The magic of the file header block.
MAGIC = b"WDF1"

#: Size of the file header block.
HEADER_SIZE = 512

#: Size of a block header: name[4] + uid u32 + size u64.
BLOCK_HEADER_SIZE = 16

#: Offsets inside the file header.
HEADER_POINT_COUNT = 0x003C
HEADER_CAPACITY = 0x0040
HEADER_COUNT = 0x0048
HEADER_ACCUMULATION_COUNT = 0x0050
HEADER_Y_SIZE = 0x0054
HEADER_X_SIZE = 0x0058
HEADER_OTHER_DATA_COUNT = 0x005C
HEADER_APPLICATION_NAME = 0x0060
HEADER_APPLICATION_NAME_END = 0x0078
HEADER_APPLICATION_VERSION = 0x0078
HEADER_APPLICATION_VERSION_END = 0x0080
HEADER_SCAN_TYPE = 0x0080
HEADER_MEASUREMENT_TYPE = 0x0084
HEADER_SPECTRAL_UNIT = 0x0098
HEADER_LASER_WAVENUMBER = 0x009C
HEADER_USERNAME = 0x00D0
HEADER_USERNAME_END = 0x00F0
HEADER_TITLE = 0x00F0
HEADER_TITLE_END = 0x0200

#: Block names we understand.
BLOCK_DATA = "DATA"
BLOCK_XLIST = "XLST"
BLOCK_YLIST = "YLST"
BLOCK_ORIGIN = "ORGN"
BLOCK_MAP = "WMAP"

#: X axis unit codes.
X_UNIT_LABELS = {
    1: "cm-1",
    2: "nm",
    3: "nm",
    4: "eV",
    5: "um",
    6: "counts",
    7: "electrons",
    8: "mm",
    9: "m",
    10: "K",
    11: "Pa",
    12: "s",
    13: "ms",
    14: "h",
    15: "d",
    16: "px",
    17: "intensity",
    18: "relative_intensity",
    19: "deg",
    20: "rad",
    21: "degC",
    22: "degF",
    23: "K/min",
    24: "windows-filetime-100ns",
    25: "us",
}

#: Measurement type labels.
MEASUREMENT_TYPES = {
    1: "single spectrum",
    2: "multi point",
    3: "map",
    4: "line focus",
    5: "depth",
    6: "time series",
}
