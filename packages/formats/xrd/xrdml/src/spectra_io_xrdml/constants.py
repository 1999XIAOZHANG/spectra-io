"""Constants of the PANalytical XRDML XML format.

XRDML is the text XML export of Malvern PANalytical (formerly PANalytical)
diffractometers. The envelope is ``xrdMeasurements`` in the
``http://www.xrdml.com/XRDMeasurement/<version>`` namespace, and every scan is
one ``scan`` element with a ``dataPoints`` block holding positions and
intensities.

The facts here are marked ``reported``: the XML is public and self-describing,
but no vendor file is committed, so the plugin stays ``experimental``.
"""

from __future__ import annotations

#: Suffix claimed by this plugin.
EXTENSIONS = (".xrdml",)

#: Root element of a XRDML document.
ROOT_ELEMENT = "xrdMeasurements"

#: Namespace prefix and element the detector looks for in the head.
NAMESPACE_PREFIX = "http://www.xrdml.com/XRDMeasurement/"

#: Element that holds one measurement (one or more scans).
MEASUREMENT_ELEMENT = "xrdMeasurement"

#: Element that holds one scan.
SCAN_ELEMENT = "scan"

#: Element that holds the sampled positions and the intensities.
DATA_POINTS_ELEMENT = "dataPoints"

#: Positions element and its children.
POSITIONS_ELEMENT = "positions"
START_POSITION_ELEMENT = "startPosition"
END_POSITION_ELEMENT = "endPosition"
SINGLE_POSITION_ELEMENT = "position"

#: Intensities element.
INTENSITIES_ELEMENT = "intensities"

#: Default scan axis and unit when the document does not declare them.
DEFAULT_AXIS = "2Theta"
DEFAULT_UNIT = "deg"

#: Unit written into ``metadata["y.unit"]``.
COUNTS_UNIT = "counts"

#: XRDML schema versions seen in the wild. The reader accepts any namespace and
#: records the one it found; this tuple only drives the documentation.
KNOWN_VERSIONS = ("1.4", "1.5", "1.6")

#: Confidence of the layout facts, mirrored in docs/provenance.md.
CONFIDENCE = "reported"
