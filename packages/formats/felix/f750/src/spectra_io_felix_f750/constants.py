"""Constants of the Felix Instruments F-750 DataViewer CSV export.

DataViewer writes one spectrum per row: identifier and property columns first,
then the 285-1200 nm absorbance channels. The published Mango DMC export has no
vendor banner, so the column signature is also accepted.
"""

from __future__ import annotations

#: File extensions this reader claims.
EXTENSIONS = (".csv",)

#: Marker strings that identify a DataViewer export.
MARKERS = ("felix", "f-750", "dataviewer")

#: Header cells that identify the public Mango DMC style export.
HEADER_CELLS = ("cultivar", "dm")

#: The producer recorded in provenance.
PRODUCER = "Felix Instruments F-750 DataViewer"

#: A metadata key prefix for the parsed preamble.
METADATA_PREFIX = "felix"
