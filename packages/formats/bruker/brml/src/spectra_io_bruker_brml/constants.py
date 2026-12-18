"""Constants of the Bruker AXS BRML powder diffraction format.

BRML is a container, not a single byte layout. Three sub-forms are known from
the public Profex format table and from the GSAS-II importer:

1. a ZIP archive with one ``Experiment0/RawData*.xml`` per scan;
2. a single XML document whose ``Datum`` elements hold comma separated values;
3. a single XML document whose values live in a binary data container.

The XML element names below are the ones GSAS-II looks for (``RawData``,
``DataRoutes/DataRoute``, ``ScanInformation``, ``Datum``, ``ScaleAxes``).
"""

from __future__ import annotations

#: Extension claimed by the plugin.
EXTENSION = ".brml"

#: ZIP local file header.
ZIP_MAGIC = b"PK\x03\x04"

#: XML roots and elements.
RAWDATA = "RawData"
DATA_ROUTES = "DataRoutes"
DATA_ROUTE = "DataRoute"
SCAN_INFORMATION = "ScanInformation"
DATUM = "Datum"
SCALE_AXES = "ScaleAxes"
SCALE_AXIS_INFO = "ScaleAxisInfo"
BINARY_DATA = "BinaryData"

#: Attributes of ScanInformation.
ATTR_MEASUREMENT_POINTS = "MeasurementPoints"
ATTR_TIME_PER_STEP = "TimePerStepEffective"

#: Attributes of ScaleAxisInfo (the stationary-detector form).
ATTR_START = "Start"
ATTR_STOP = "Stop"
ATTR_INCREMENT = "Increment"

#: Columns inside one Datum row of the scanning form. Columns 0 and 1 are
#: time and temperature; column 2 is 2-theta; column 3 is the raw count and
#: column 4 an optional counting-time-normalised count.
COL_TWO_THETA = 2
COL_COUNTS = 3
COL_COUNTS_NORMALISED = 4

#: In the stationary form the first three values are metadata and the counts
#: start here.
NOSCAN_COUNTS_START = 3

#: Binary data container: only explicit, self-describing payloads are accepted.
BINARY_ENCODING = "base64"
BINARY_DTYPES = {"float32": "f4", "float64": "f8"}
BINARY_ENDIANS = {"little": "<", "big": ">"}
DEFAULT_BINARY_ENDIAN = "little"

#: A scan needs at least this many points to be meaningful.
MIN_POINTS = 2
