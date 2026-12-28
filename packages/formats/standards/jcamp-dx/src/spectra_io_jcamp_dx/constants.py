"""Constants of the JCAMP-DX format.

JCAMP-DX is an open standard, so unlike the vendor formats these facts come from the
standard itself rather than from reverse engineering.
"""

from __future__ import annotations

#: File extensions used by this plugin.
EXTENSIONS = (".jdx", ".dx")

#: Leading bytes that identify a JCAMP-DX file.
MAGIC = (b"##TITLE", b"##JCAMPDX", b"##XYDATA", b"##DATATYPE")

#: Labels a content detector accepts at the start of a line. ``JCAMP-DX`` is the
#: canonical spelling, ``JCAMPDX`` the one this writer emits and ``TITLE`` the
#: first record of every well formed file.
DETECT_LABELS = ("JCAMP-DX", "JCAMPDX", "TITLE")

#: How many lines of the head window the detector inspects. The records that
#: identify the format sit at the top, so a long table that happens to contain a
#: ``##TITLE=`` cell far down the file is not claimed.
DETECT_LINES = 20

#: The version of the standard this writer emits.
JCAMPDX_VERSION = "4.24"

#: Header record keys the reader understands.
KEY_XYDATA = "XYDATA"
KEY_XYPOINTS = "XYPOINTS"
KEY_XUNITS = "XUNITS"
KEY_YUNITS = "YUNITS"
KEY_XFACTOR = "XFACTOR"
KEY_YFACTOR = "YFACTOR"
KEY_XOFFSET = "XOFFSET"
KEY_YOFFSET = "YOFFSET"
KEY_TITLE = "TITLE"
KEY_DATATYPE = "DATATYPE"

#: ``##DATA TYPE=`` is the label the standard itself uses; the reader treats it
#: as ``DATATYPE`` so the old and the canonical spelling behave the same.
KEY_DATATYPE_ALIAS = "DATA TYPE"

#: NTUPLES records: one page per dependent variable, values in an ASDF table.
KEY_DATA_TABLE = "DATA TABLE"
KEY_PAGE = "PAGE"
KEY_NTUPLES = "NTUPLES"
KEY_VAR_NAME = "VAR_NAME"
KEY_SYMBOL = "SYMBOL"
KEY_VAR_DIM = "VAR_DIM"
KEY_UNITS = "UNITS"
KEY_FACTOR = "FACTOR"
KEY_FIRST = "FIRST"
KEY_LAST = "LAST"

#: Encoding of an XY block: x and y values interleaved.
XY = "XY"

#: Encodings we recognise but do not implement yet.
UNSUPPORTED_ENCODINGS = ("XYM", "XYIR", "XYXY")

#: The only NTUPLES data-table form this reader understands: X on every line,
#: a single dependent variable whose values are differences from the previous
#: one (:math:`(X++(R..R))` in the standard's notation). The trailing word is
#: the table type, ``XYDATA`` for spectra and ``PROFILE`` for 2D pages.
DATA_TABLE_PATTERN = (
    r"\(\s*X\+\+\(\s*(?P<symbol>[A-Za-z])\s*\.\.\s*(?P=symbol)\s*\)\s*\)"
    r"\s*(?:,\s*(?P<table>[A-Za-z][A-Za-z /]*))?\s*"
)

#: Pseudo-digits of the SQZ compression: an SQZ code replaces the sign and the
#: leading digit of a value that is stored in full. ``@`` is zero.
SQZ_DIGITS = {
    "@": 0,
    "A": 1,
    "B": 2,
    "C": 3,
    "D": 4,
    "E": 5,
    "F": 6,
    "G": 7,
    "H": 8,
    "I": 9,
    "a": -1,
    "b": -2,
    "c": -3,
    "d": -4,
    "e": -5,
    "f": -6,
    "g": -7,
    "h": -8,
    "i": -9,
}

#: Pseudo-digits of the DIF compression: an DIF code replaces the sign and the
#: leading digit of the difference to the previous value. ``%`` is a difference
#: of zero, i.e. the value repeats.
DIF_DIGITS = {
    "%": 0,
    "J": 1,
    "K": 2,
    "L": 3,
    "M": 4,
    "N": 5,
    "O": 6,
    "P": 7,
    "Q": 8,
    "R": 9,
    "j": -1,
    "k": -2,
    "l": -3,
    "m": -4,
    "n": -5,
    "o": -6,
    "p": -7,
    "q": -8,
    "r": -9,
}

#: Pseudo-digits of the DUP compression (a run of identical values). Recognised
#: so the reader can name the unsupported code instead of guessing a value.
DUP_DIGITS = {
    "S": 1,
    "T": 2,
    "U": 3,
    "V": 4,
    "W": 5,
    "X": 6,
    "Y": 7,
    "Z": 8,
    "s": 9,
}

#: Values on a line may carry a fraction; the scan stops at the first other byte.
FRACTION_DIGITS = "0123456789."
