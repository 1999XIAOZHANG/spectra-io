"""Constants of the FOSS NSAS / Rapitec ``.DA`` record and ``.CN`` references.

This file is the single source of truth for the layout. Offsets are relative to
the start of a record, values are little endian. See
docs/formats/foss/nsas-da.md for the evidence behind every field.
"""

from __future__ import annotations

#: File extensions handled by this plugin.
EXTENSIONS = (".da",)

#: Bytes of the fixed record header.
HEADER_BYTES = 128

#: Record alignment; every record is padded up to this boundary.
RECORD_ALIGNMENT = 128

#: Accepted instrument words.
INSTRUMENT_WORDS = (0, 5000, 6500)

#: Accepted geometries: points -> (wavelength start, wavelength end).
#: Every entry is a content-level whitelist: a record whose point count is not
#: a key here is rejected, not guessed.
GEOMETRIES = {
    700: (1100, 2500),
    1050: (400, 2500),
    1700: (800, 1650),
    4200: (400, 2500),
}

#: Point counts that are recognised as NSAS but deliberately rejected. The
#: 3101 point Vision geometry is outside the observed record span, so the reader
#: names it instead of reporting a generic unsupported geometry.
REJECTED_GEOMETRIES = {
    3101: "Vision",
}

#: Point counts accepted by the reader, in ascending order.
SUPPORTED_POINT_COUNTS = tuple(sorted(GEOMETRIES))

#: Header fields, relative to the start of a record.
OFFSET_INSTRUMENT = 0x00
OFFSET_RECORD_NUMBER = 0x02
OFFSET_SAMPLE_ID = 0x04
LENGTH_SAMPLE_ID = 10
OFFSET_POINTS = 0x0E
OFFSET_WAVELENGTH_START = 0x10
OFFSET_WAVELENGTH_END = 0x12
OFFSET_ACQUISITION = 0x14
OFFSET_MATH = 0x16
OFFSET_CONSTITUENTS = 0x1E
OFFSET_TIMESTAMP = 0x40
TIMESTAMP_WORDS = ("day", "month", "year", "hour", "minute", "second")
OFFSET_SCANS = 0x4C
OFFSET_EXTRA_YEAR = 0x4E
OFFSET_TRANSDUCERS = 0x50
TRANSDUCER_COUNT = 3
OFFSET_SPECTRUM = 0x80

#: ``.CN`` companion layout: a 384 byte header of name slots, then one 128 byte
#: row per ``.DA`` record with 32 float32 slots.
CN_HEADER_BYTES = 384
CN_NAME_BYTES = 10
CN_SLOTS = 32
CN_ROW_BYTES = 128
CN_EXTENSION = ".cn"

#: Observed constituents counts stay within the 32 slot limit.
MAX_CONSTITUENTS = 32


def record_bytes(points: int) -> int:
    """Bytes of one record, padded to the alignment boundary."""
    unpadded = HEADER_BYTES + 4 * points
    return -(-unpadded // RECORD_ALIGNMENT) * RECORD_ALIGNMENT
