"""Constants of the VIAVI MicroNIR CSV export.

MicroNIR Pro and OnSite write one spectrum per row, with sample identifiers in
front of the numeric wavelength columns. Native ``.sam`` and ``.pri`` files are
outside this text-only plugin.
"""

from __future__ import annotations

#: File extensions this reader claims.
EXTENSIONS = (".csv",)

#: Marker strings that identify a MicroNIR export.
MARKERS = ("micronir", "viavi", "jdsu")

#: The producer recorded in provenance.
PRODUCER = "VIAVI MicroNIR Pro / OnSite"

#: A metadata key prefix for the parsed preamble.
METADATA_PREFIX = "viavi"
