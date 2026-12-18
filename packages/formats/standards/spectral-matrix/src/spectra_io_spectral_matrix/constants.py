"""Constants of wide spectral matrix exports.

A spectral matrix stores one complete spectrum per row: metadata and target
columns come first, then the numeric wavelength columns. The axis may also be
declared by a literal ``Wavelengths:`` block.
"""

from __future__ import annotations

#: File extensions this reader claims.
EXTENSIONS = (".csv", ".txt")

#: The literal line that starts a wavelengths block.
WAVELENGTHS_MARKER = "Wavelengths:"

#: The producer recorded in provenance.
PRODUCER = "instrument export software"

#: A metadata key prefix for the parsed preamble.
METADATA_PREFIX = "spectral_matrix"
