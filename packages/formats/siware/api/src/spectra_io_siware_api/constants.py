"""Constants of the Si-Ware / Spectro API export.

The JSON payload carries one measurement inside a ``measurement`` object with
``wavelengths`` and ``absorbance`` arrays. The companion CSV stream is an
axis-first table with a Si-Ware marker comment.
"""

from __future__ import annotations

#: File extensions this reader claims.
EXTENSIONS = (".json", ".csv")

#: JSON keys that identify the measurement payload.
MEASUREMENT_KEY = "measurement"
WAVELENGTHS_KEY = "wavelengths"
ABSORBANCE_KEY = "absorbance"

#: Marker strings that identify a companion CSV stream.
CSV_MARKERS = ("si-ware", "siware", "neospectra api", "spectro inc")

#: The default axis unit when the payload does not declare one.
DEFAULT_UNIT = "nm"

#: The producer recorded in provenance.
PRODUCER = "Spectro Inc. / Si-Ware API"

#: A metadata key prefix for API fields.
METADATA_PREFIX = "siware"
