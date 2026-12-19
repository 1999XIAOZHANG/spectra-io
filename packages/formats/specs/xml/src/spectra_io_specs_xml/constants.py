"""Constants of the SpecsLab 2 XML format.

SpecsLab 2 writes its measurement tree with a CORBA XML serializer, so the
document is not a vendor schema with a fixed namespace: element tags are the
*type* names of the serialized values (``sequence``, ``struct``, ``double``,
``string``, ...) and the meaning of a value is carried by its ``name``
attribute and by the ``type_name``/``type_id`` attributes of its parent.

This module is the single source of truth for the structure the reader relies
on. See docs/formats/specs/xml.md for the confidence level of every fact.
"""

from __future__ import annotations

#: The only extension the format uses. It is a hint, not the evidence: three
#: plugins share ``.xml`` and the detection score decides between them.
EXTENSIONS = (".xml",)

#: Content markers of a SpecsLab 2 file, all three required.
#: ``<?xml`` is the declaration, ``XMLSerializer2`` names the CORBA serializer
#: in the leading comment, and ``specs.de`` appears in the ``type_id``
#: attributes of the serialized structs.
MARKERS = (b"<?xml", b"XMLSerializer2", b"specs.de")

#: Element tags of the serializer that carry a list of values.
SEQUENCE_TAGS = ("sequence", "array")

#: Element tag of a record whose children are named fields.
STRUCT_TAG = "struct"

#: Element tag that wraps a value of arbitrary type.
ANY_TAG = "any"

#: Scalar element tags: the tag names the type, the text is the value.
STRING_TAGS = ("string", "enum")

#: Integer scalar tags.
INTEGER_TAGS = ("ulong", "long", "ushort", "short", "octet")

#: Floating point scalar tags.
FLOAT_TAGS = ("double", "float")

#: Boolean scalar tag.
BOOLEAN_TAG = "boolean"

#: Attributes that describe an element.
ATTR_NAME = "name"
ATTR_TYPE_NAME = "type_name"
ATTR_LENGTH = "length"
ATTR_VERSION = "version"

#: Reserved keys of a decoded struct. Attribute names are XML NAMETOKENs, so a
#: leading ``@`` can never collide with a serialized field name.
TYPE_KEY = "@type"
ELEMENT_KEY = "@element"

#: ``type_name`` values of the two structs that carry measurement data.
REGION_GROUP_TYPE = "RegionGroup"
REGION_DATA_TYPE = "RegionData"

#: Older SpecsLab variants do not write ``type_name`` on those structs; the
#: group/region identity is then the text of the ``name`` field, prefixed.
REGION_GROUP_PREFIX = "RegionGroup_"
REGION_DATA_PREFIX = "RegionData_"

#: Field names inside a ``RegionGroup`` / ``RegionData`` struct.
FIELD_NAME = "name"
FIELD_REGIONS = "regions"
FIELD_REGION = "region"
FIELD_CYCLES = "cycles"
FIELD_COMPACT_CYCLES = "compact_cycles"
FIELD_SCANS = "scans"
FIELD_COUNTS = "counts"
FIELD_TRANSMISSION = "transmission"
FIELD_MCD_HEAD = "mcd_head"
FIELD_MCD_TAIL = "mcd_tail"
FIELD_ANALYZER_INFO = "analyzer_info"
FIELD_SOURCE_INFO = "source_info"
FIELD_DETECTORS = "detectors"

#: Field names inside the ``RegionDef`` struct (``<struct name="region">``).
FIELD_ANALYSIS_METHOD = "analysis_method"
FIELD_ANALYZER_LENS = "analyzer_lens"
FIELD_ANALYZER_SLIT = "analyzer_slit"
FIELD_SCAN_MODE = "scan_mode"
FIELD_NUM_SCANS = "num_scans"
FIELD_CURVES_PER_SCAN = "curves_per_scan"
FIELD_VALUES_PER_CURVE = "values_per_curve"
FIELD_DWELL_TIME = "dwell_time"
FIELD_SCAN_DELTA = "scan_delta"
FIELD_EXCITATION_ENERGY = "excitation_energy"
FIELD_KINETIC_ENERGY = "kinetic_energy"
FIELD_KINETIC_ENERGY_BASE = "kinetic_energy_base"
FIELD_PASS_ENERGY = "pass_energy"
FIELD_EFFECTIVE_WORKFUNCTION = "effective_workfunction"
FIELD_EXCITATIONS = "excitations"
FIELD_ENERGY = "energy"

#: Offset between the analyzer energy scale and the first channel centre, in eV.
#: The reference implementation adds one electron-volt when it derives the
#: binding-energy axis; with it a 1403-point survey at 0.5 eV spans exactly
#: 701 eV down to 0 eV. See docs/formats/specs/xml.md.
BINDING_ENERGY_OFFSET = 1.0

#: Axis kinds recorded in the metadata.
AXIS_BINDING_ENERGY = "binding_energy"
AXIS_KINETIC_ENERGY = "kinetic_energy"
AXIS_INDEX = "index"

#: Units of the axis kinds we can name.
AXIS_UNITS = {
    AXIS_BINDING_ENERGY: "eV",
    AXIS_KINETIC_ENERGY: "eV",
}

#: Separator between a region group and a region name when both are needed.
NAME_SEPARATOR = "__"

#: Leading bytes that are scanned for the serializer / software version. The
#: version lives in the comment that precedes the document element.
VERSION_HEAD_BYTES = 2048

#: Patterns of the version strings in that comment.
SERIALIZER_VERSION_PATTERN = r"XMLSerializer2\s+([0-9][\w.\-]*)"
SPECSLAB_VERSION_PATTERN = r"\bfrom SL\s+([0-9][\w.\-]*)"
