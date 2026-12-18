"""Constants of the ENVI cube and ERDAS LAN formats.

Every offset and enum lives here so the reader has one source of truth.

Sources
-------
- ENVI header: the public ENVI header description (``ENVI`` first line, then
  ``key = value`` pairs). The field names used below are the ones written by
  ENVI and by Spectral Python's ``envi`` writer.
- ERDAS LAN: the 128 byte ``HEAD74`` header described by the public ERDAS
  Imagine format notes. ``bands`` sits at byte 8, ``rows`` at 16 and ``cols``
  at 20, all little-endian unsigned 32 bit integers; the payload is BIL
  uint16.
"""

from __future__ import annotations

#: First line of an ENVI header.
HEADER_MAGIC = "ENVI"

#: Canonical header suffix. ENVI also accepts the payload name plus ".hdr"
#: (``cube.dat.hdr``), which is the second candidate the reader tries.
HEADER_SUFFIX = ".hdr"

#: ENVI data type code -> numpy type without a byte order prefix.
DATA_TYPES: dict[int, str] = {
    1: "u1",  # unsigned 8 bit
    2: "i2",  # signed 16 bit
    3: "i4",  # signed 32 bit
    4: "f4",  # IEEE float32
    5: "f8",  # IEEE float64
    12: "u2",  # unsigned 16 bit
}

#: ENVI byte order code: 0 = little endian, 1 = big endian.
BYTE_ORDER_LITTLE = 0
BYTE_ORDER_BIG = 1

#: Interleave codes, lower case as they appear in the header.
INTERLEAVE_BSQ = "bsq"
INTERLEAVE_BIL = "bil"
INTERLEAVE_BIP = "bip"
INTERLEAVES = (INTERLEAVE_BSQ, INTERLEAVE_BIL, INTERLEAVE_BIP)

#: ENVI leaves ``interleave`` out for the oldest files; the documented default
#: is band sequential.
DEFAULT_INTERLEAVE = INTERLEAVE_BSQ

#: Signal dimension names for a cube. The self-variable stays "x" so
#: ``Dataset.x`` returns the wavelength (or band index) coordinate.
DIM_ROW = "row"
DIM_COL = "col"
DIM_X = "x"
CUBE_DIMS = (DIM_ROW, DIM_COL, DIM_X)

#: Header keys the reader consumes.
KEY_SAMPLES = "samples"
KEY_LINES = "lines"
KEY_BANDS = "bands"
KEY_DATA_TYPE = "data type"
KEY_INTERLEAVE = "interleave"
KEY_BYTE_ORDER = "byte order"
KEY_HEADER_OFFSET = "header offset"
KEY_DATA_FILE = "data file"
KEY_WAVELENGTH = "wavelength"
KEY_WAVELENGTH_UNITS = "wavelength units"

#: ERDAS LAN magic and header layout.
LAN_MAGIC = b"HEAD74"
LAN_HEADER_SIZE = 128
LAN_BANDS_OFFSET = 8
LAN_ROWS_OFFSET = 16
LAN_COLS_OFFSET = 20
LAN_DTYPE = "<u2"

#: Metadata key that records whether the x axis came from the header or is a
#: plain band index.
WAVELENGTH_SOURCE_KEY = "wavelength_source"
WAVELENGTH_SOURCE_HEADER = "header"
WAVELENGTH_SOURCE_BAND_INDEX = "band_index"
