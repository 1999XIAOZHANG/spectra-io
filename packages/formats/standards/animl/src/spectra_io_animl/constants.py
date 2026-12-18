"""Constants for AnIML XML documents."""

from __future__ import annotations

#: Extensions handled by the plugin.
EXTENSIONS = (".animl",)

#: Root element token that identifies an AnIML document, namespace or not.
ROOT_TOKEN = b"<AnIML"
PREFIXED_ROOT_TOKEN = b":AnIML"

#: AnIML array element names that hold numeric measurement values.
NUMERIC_ARRAYS = (
    "Float64Array",
    "Float32Array",
    "Int64Array",
    "Int32Array",
)

#: Unit element names, plus the attribute that spells the unit.
UNIT_TAGS = ("Unit", "SIUnit")
UNIT_ATTRIBUTE = "label"

#: Element and attribute names of the AnIML envelope used by the reader.
TAG_SAMPLE_ID = "SampleID"
TAG_SERIES = "Series"
TAG_INDIVIDUAL_RESULTS = "IndividualResults"
TAG_RESULT_SET = "ResultSet"
TAG_DATA = "Data"
ATTR_X_CATEGORY = "xAxisCategory"
ATTR_Y_CATEGORY = "yAxisCategory"
ATTR_TECHNIQUE = "technique"
ATTR_SAMPLE_ID = "sampleID"
