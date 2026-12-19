"""Constants of the Horiba LabSpec exports handled by this plugin.

Three containers share the plugin:

* a ``#key=value`` text export (``.txt``, ``.dat``) with numeric rows;
* a LabSpec 6 binary single-spectrum container (``.l6s``);
* a LabSpec XML export (``.xml``) whose elements carry stable ``ID`` values.

This file is the single source of truth for those markers, units and tags. See
docs/formats/horiba/labspec.md for the evidence and its confidence level.
"""

from __future__ import annotations

#: File extensions handled by this plugin. ``.txt`` stays first so the shared
#: fixture generator and the generic table routing keep working unchanged.
EXTENSIONS = (".txt", ".dat", ".l6s", ".xml")

#: Header key that carries the type of an axis.
KEY_AXIS_TYPE = "AxisType"

#: Header key that carries the unit of an axis.
KEY_AXIS_UNIT = "AxisUnit"

#: Unit strings mapped to the units we use.
UNIT_ALIASES = {
    "nm": "nm",
    "nanometer": "nm",
    "um": "um",
    "micron": "um",
    "cm-1": "cm-1",
    "cm^-1": "cm-1",
    "cm⁻¹": "cm-1",
    "1/cm": "cm-1",
    "ev": "eV",
}

#: LabSpec 6 binary container shared by ``.l6s`` and ``.l6m``.
MAGIC = b"LabSpec6"

#: Container prefix: magic (12 bytes), flags (4 bytes) and four reserved bytes.
PREFIX_BYTES = 0x14
FLAGS_OFFSET = 0x0C
FLAG_COMPRESSED = 0x01
FLAG_BYTE_SHUFFLE = 0x04

#: Type tag that precedes a labelled payload.
TYPE_TAG = b"typm\x01\x00\x00\x00"

#: Unit tag; a NUL terminated unit string follows it.
UNIT_TAG = b"uni\x7c\x01\x00\x00\x00"

#: Count tag; the float32 value count sits 12 bytes after its start.
COUNT_TAG = bytes.fromhex("dbd46c7d")
COUNT_OFFSET = 12

#: Data tag; the float32 payload starts 16 bytes after its start.
DATA_TAG = bytes.fromhex("e374616d")
DATA_OFFSET = 16

#: Search windows used to associate the tags of one payload.
UNIT_WINDOW = 96
CONTEXT_BEFORE = 128
CONTEXT_AFTER = 256

#: Upper bound on a plausible value count.
MAX_VALUES = 10_000_000

#: Payload labels of a single-spectrum ``.l6s`` container.
LABEL_SPECTRAL_AXIS = "Spectr"
LABEL_INTENSITY = "Intens"

#: Warning emitted on every binary read, because the layout is not vendor
#: documented and only uncompressed containers are decoded.
BINARY_WARNING = "horiba_labspec6_binary_experimental"

#: LabSpec XML export structure. Element tags carry no meaning; the ``ID``
#: attribute does, and the values below were observed to be stable.
XML_TAG_TREE = "LSX_Tree"
XML_TAG_MATRIX = "LSX_Matrix"
XML_TAG_ROW = "LSX_Row"
XML_TAG_PREFIX = "LSX"
XML_ATTR_ID = "ID"
XML_ATTR_SIZE = "Size"

XML_ID_METADATA_ROOT = "0x6C62D4D9"
XML_ID_TITLE = "0x6C7469D9"
XML_ID_MEASUREMENT_TYPE = "0x6D707974"
XML_ID_AXIS_CONTAINER = "0x7A74D9D6"
XML_ID_AXIS_ROOT = "0x7B697861"
XML_ID_SIGNAL_TYPE = "0x0"
XML_ID_SIGNAL_AXIS = "0x1"
XML_ID_NAV1 = "0x2"
XML_ID_NAV2 = "0x3"
XML_ID_AXIS_ARRAY = "0x7D6CD4DB"
XML_ID_UNITS = "0x7C696E75"
XML_ID_NAME = "0x6D707974"
XML_ID_DATE = "0x7CECDBD7"
XML_ID_SETUP = "0x8716361"
XML_ID_FILE_INFO = "0x7C73E2D2"
XML_ID_KEY = "0x6D6D616E"
XML_ID_VALUE1 = "0x7D6C61DB"
XML_ID_VALUE2 = "0x8736F70"

#: Metadata keys whose second stored value is the calibrated one. The XML tree
#: keeps a display string and a numeric value; for these keys the numeric one
#: is the measurement parameter.
XML_SECOND_VALUE_KEYS = (
    "Objective",
    "Grating",
    "ND Filter",
    "Laser (nm)",
    "Spectro (nm)",
)

#: XML unit suffixes. LabSpec appends ``abs`` to absolute wavenumbers.
XML_ABSOLUTE_WAVENUMBER_SUFFIX = "abs"
