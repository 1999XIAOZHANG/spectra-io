"""Constants of FOSS WinISI / ISIscan text exports.

WinISI and ISIscan can export a spectral matrix as either a ``Wavelengths:``
block or a wide CSV whose leading columns hold sample identifiers and
constituent reference values.
"""

from __future__ import annotations

#: File extensions this reader claims.
EXTENSIONS = (".txt", ".csv")

#: Marker strings that identify a FOSS text export. The native binary reader
#: lives in a separate package and is deliberately not matched here.
MARKERS = (
    "spectra and constituent data file",
    "isiscan",
    "winisi",
    "foss nirsystems",
    "nirsystems",
)

#: The producer recorded in provenance.
PRODUCER = "FOSS NIRSystems / ISIscan / WinISI"

#: A metadata key prefix for the parsed preamble.
METADATA_PREFIX = "foss"
