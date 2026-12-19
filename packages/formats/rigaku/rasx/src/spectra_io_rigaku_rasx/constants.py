"""Constants for the Rigaku SmartLab ``.rasx`` archive.

A ``.rasx`` file is a ZIP archive. The names below are the only facts the
reader relies on:

``root.xml``
    Lists one direct child per measurement, named ``Data0``, ``Data1``, ...

``DataN/MesurementConditionsN.xml``
    Measurement conditions. The vendor spelling really is ``Mesurement``
    (one ``s``); both the misspelling and the corrected spelling are accepted
    when looking for the file, but the misspelling is what SmartLab writes.

``DataN/ProfileN.txt``
    The scan itself: one text row per point, with the scan angle, the
    intensity and (usually) an attenuator factor. Public converters describe
    the columns as tab separated.

The exact ``root.xml`` schema and the exact conditions schema change between
SmartLab Studio II versions, so neither is hard-coded: the reader uses the
``Data*`` element names and a tolerant leaf lookup for the condition fields.

No vendor file is committed; the facts are marked with their confidence in
``docs/formats/rigaku/rasx.md``.
"""

from __future__ import annotations

#: The only suffix this plugin claims.
EXTENSIONS = (".rasx",)

#: ZIP local-file-header signature. A ``.rasx`` must start with it.
ZIP_MAGIC = b"PK\x03\x04"

#: The manifest member that lists the measurements.
ROOT_MEMBER = "root.xml"

#: Prefix of one measurement directory inside the archive.
DATA_PREFIX = "Data"

#: Name parts of the two per-measurement files.
CONDITIONS_PREFIX = "MesurementConditions"
CONDITIONS_SUFFIX = ".xml"
#: SmartLab's misspelling, with the second "s" restored, is accepted too.
CONDITIONS_ALTERNATE_PREFIX = "MeasurementConditions"
PROFILE_PREFIX = "Profile"
PROFILE_SUFFIX = ".txt"

#: Archive member separators. Windows tools occasionally write backslashes.
MEMBER_SEPARATORS = ("/", "\\")

#: Row separators inside ``ProfileN.txt``. Public converters use tabs; commas,
#: semicolons and plain whitespace are accepted because exports differ.
PROFILE_SEPARATORS = ("\t", ",", ";")

#: Leading characters of a comment line inside ``ProfileN.txt``.
PROFILE_COMMENT_PREFIXES = ("#", "!", "//")

#: Column positions: angle, intensity, optional attenuator factor.
COL_ANGLE = 0
COL_INTENSITY = 1
COL_ATTENUATOR = 2

#: How many columns are interpreted. Extra columns are counted but not read.
MAX_COLUMNS = 3

#: A pattern needs at least two points to define an axis.
MIN_POINTS = 2

#: Axis fallbacks when the conditions XML says nothing.
DEFAULT_AXIS_LABEL = "2Theta"
DEFAULT_AXIS_UNIT = "deg"
COUNTS_LABEL = "counts"
COUNTS_UNIT = "counts"

#: Byte-order marks used to pick the profile encoding.
UTF8_BOM = b"\xef\xbb\xbf"
UTF16_BOMS = (b"\xff\xfe", b"\xfe\xff")

#: Fallback encodings after a BOM check. ``utf-8-sig`` strips a UTF-8 BOM.
TEXT_ENCODINGS = ("utf-8-sig", "utf-8", "cp932", "latin-1")

#: Last path component names that carry the scan-axis description.
AXIS_ELEMENT = "Axis"
SCAN_STATE = "scan"

#: Attribute names of an ``Axis`` element.
AXIS_NAME_ATTR = "Name"
AXIS_STATE_ATTR = "State"
AXIS_POSITION_ATTR = "Position"
AXIS_UNIT_ATTR = "Unit"
AXIS_OFFSET_ATTR = "Offset"
AXIS_RESOLUTION_ATTR = "Resolution"

#: Leaf names that may carry the X-ray target.
TARGET_NAMES = ("target", "targetname", "anode", "xraytarget")

#: Leaf names that may carry the scan start, stop and step.
START_NAMES = ("start", "startposition", "scanstart", "scanstartposition")
STOP_NAMES = ("stop", "end", "stopposition", "endposition", "scanstop", "scanend")
STEP_NAMES = ("step", "stepsize", "scanstep", "scanstepsize")
SPEED_NAMES = ("speed", "scanspeed")

#: Leaf names that may carry the sample name.
SAMPLE_NAMES = ("samplename", "sampleid", "samplenumber")

#: Leaf names that may carry a slit value.
SLIT_NAMES = ("slit", "divergence", "receiving", "soller", "antiscatter", "scatter")

#: Confidence of the layout facts, as recorded in the format document.
CONFIDENCE = "reported"
