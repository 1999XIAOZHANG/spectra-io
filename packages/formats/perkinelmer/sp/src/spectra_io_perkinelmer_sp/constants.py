"""Constants of the PerkinElmer .sp format.

The binary variant ("PEPE") is a recursive tree of blocks. The ASCII variant
("PEDS") is a plain text export of the same measurement.
"""

from __future__ import annotations

#: The magic of the binary variant.
MAGIC_BINARY = b"PEPE"

#: The prefix of the ASCII variant.
MAGIC_ASCII = b"PE "

#: Marker that identifies the ASCII variant. ``PE `` alone is a common English
#: prefix, so the detector also requires this marker in the head.
ASCII_MARKER = b"PEDS"

#: How many leading bytes are searched for :data:`ASCII_MARKER`.
ASCII_MARKER_WINDOW = 200

#: Offset of the fixed description that follows the magic.
DESCRIPTION_OFFSET = 4

#: Length of the fixed description.
DESCRIPTION_LENGTH = 40

#: Offset of the first block.
BLOCK_START = DESCRIPTION_OFFSET + DESCRIPTION_LENGTH

#: Size of a block header: u16 id + i32 length.
BLOCK_HEADER_SIZE = 6

#: Top level block ids.
BLOCK_DATASET = 120
BLOCK_HISTORY = 121

#: Member block ids inside a data set.
DATA_TYPE = 35697
ABSCISSA_RANGE = 35698
ORDINATE_RANGE = 35699
INTERVAL = 35700
NUM_POINTS = 35701
SAMPLING_METHOD = 35702
X_AXIS_LABEL = 35703
Y_AXIS_LABEL = 35704
X_AXIS_UNIT_TYPE = 35705
Y_AXIS_UNIT_TYPE = 35706
FILE_TYPE = 35707
DATA = 35708
NAME = 35709
CHECKSUM = 35710
HISTORY_RECORD = 35711
INVALID_REGION = 35712
ALIAS = 35713
EVENT_MARKERS = 35714

#: Payload type codes (the first two bytes of every payload).
TYPE_ENUM = 0x7515
TYPE_COORD_ARRAY = 0x7516
TYPE_ULONG = 0x751A
TYPE_COORD = 0x751B
TYPE_DOUBLE = 0x751C
TYPE_COORD_RANGE = 0x751D
TYPE_CHAR = 0x7523
TYPE_LONG = 0x752B
TYPE_UINT = 0x752C
TYPE_INT = 0x752D
TYPE_USHORT = 0x752E

#: Human readable names for the member blocks.
BLOCK_NAMES = {
    DATA_TYPE: "data type",
    ABSCISSA_RANGE: "abscissa range",
    ORDINATE_RANGE: "ordinate range",
    INTERVAL: "interval",
    NUM_POINTS: "number of points",
    SAMPLING_METHOD: "sampling method",
    X_AXIS_LABEL: "x axis label",
    Y_AXIS_LABEL: "y axis label",
    X_AXIS_UNIT_TYPE: "x axis unit type",
    Y_AXIS_UNIT_TYPE: "y axis unit type",
    FILE_TYPE: "file type",
    DATA: "data",
    NAME: "name",
    CHECKSUM: "checksum",
    HISTORY_RECORD: "history",
    ALIAS: "alias",
    EVENT_MARKERS: "event markers",
}
