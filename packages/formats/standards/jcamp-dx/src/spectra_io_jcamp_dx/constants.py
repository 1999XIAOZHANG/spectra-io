"""Constants of the JCAMP-DX format.

JCAMP-DX is an open standard, so unlike the vendor formats these facts come from the
standard itself rather than from reverse engineering.
"""

from __future__ import annotations

#: File extensions used by this plugin.
EXTENSIONS = (".jdx", ".dx")

#: Leading bytes that identify a JCAMP-DX file.
MAGIC = (b"##TITLE", b"##JCAMPDX", b"##XYDATA", b"##DATATYPE")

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

#: Encoding of an XY block: x and y values interleaved.
XY = "XY"

#: Encodings we recognise but do not implement yet.
UNSUPPORTED_ENCODINGS = ("XYM", "XYIR", "XYXY")
