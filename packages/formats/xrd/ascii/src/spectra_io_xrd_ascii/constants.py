"""Constants of the XRD ASCII exports handled by this package.

Four suffixes are covered, and each one is a plain text column dump with a
different amount of header:

``.xy`` / ``.xye``
    Two (or three) numeric columns: angle, intensity and optionally the
    estimated standard deviation. Both headerless and headered exports exist,
    so the layout is decided from the content, never from the suffix alone.

``.ras``
    Rigaku RAD/Ultima text export. Keyword lines wrapped in ``*...*`` form a
    header, then ``*RAS_DATA_START*`` opens one data block per scan.

``.uxd``
    Bruker DIFFRAC text export. Header records start with ``_`` and the data
    section is a bare angle/intensity table.

The facts below are marked with their confidence in
``docs/formats/xrd/ascii.md``; no real vendor file is committed.
"""

from __future__ import annotations

#: Suffixes this plugin claims. Deliberately no ``.csv/.txt``: those belong to
#: the generic table readers and must never be taken over.
EXTENSIONS = (".xy", ".xye", ".ras", ".uxd")

#: Rigaku RAS section markers.
RAS_HEADER_START = "*RAS_HEADER_START*"
RAS_HEADER_END = "*RAS_HEADER_END*"
RAS_DATA_START = "*RAS_DATA_START*"
RAS_DATA_END = "*RAS_DATA_END*"

#: Marker of the keyword lines in a RAS header.
RAS_KEYWORD_DELIMITER = "*"

#: Bruker DIFFRAC UXD header record prefix.
UXD_RECORD_PREFIX = "_"

#: UXD header keys that identify the angle column. Compared case-insensitively.
UXD_AXIS_KEYS = ("_2theta", "_2theta/theta", "_theta", "_twotheta")

#: UXD header keys that identify the intensity column.
UXD_COUNTS_KEYS = ("_counts", "_intensity", "_i")

#: Header fragments that mark the first column as a diffraction angle. The
#: fragments are looked for in the lowercase header text.
AXIS_LABELS = ("2theta", "2-theta", "2θ", "2 theta", "twotheta", "theta", "angle")

#: Header fragments that mark a d-spacing axis instead of an angle.
D_SPACING_LABELS = ("d-spacing", "d spacing", "d(å)", "d(angstrom)")

#: Header fragments that mark the intensity column.
COUNTS_LABELS = ("counts", "cps", "intensity", "i(cts)", "cts")

#: A diffraction pattern is dense; anything shorter is treated as a table.
MIN_POINTS = 20

#: A 2theta axis must stay inside this range, in degrees. The bound is a
#: sanity check on a headerless file, not a physical claim.
TWO_THETA_RANGE = (0.0, 180.0)

#: Smallest allowed axis span, in degrees, for a headerless file.
MIN_TWO_THETA_SPAN = 1.0

#: Separators accepted between columns.
COLUMN_SEPARATORS = (",", ";", "\t")

#: How many leading lines are inspected for a header.
HEADER_LINE_LIMIT = 60

#: Confidence of each layout fact, as recorded in docs/provenance.md style.
#: ``reported`` means a public description or an independent implementation
#: agrees, but no vendor file has been read here.
CONFIDENCE = {
    "xy": "reported",
    "xye": "reported",
    "ras": "reported",
    "uxd": "reported",
}
