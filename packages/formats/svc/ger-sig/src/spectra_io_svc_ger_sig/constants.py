"""Constants of the Spectra Vista / GER SIG ASCII export.

A SIG file is a ``key=value`` acquisition header followed by a ``data=`` line
and four whitespace-separated columns: wavelength, reference, target and
reflectance. Both SVC PDA and laptop firmware layouts use this envelope.
"""

from __future__ import annotations

#: File extensions this reader claims.
EXTENSIONS = (".sig",)

#: The banner that starts a SIG file.
HEADER_MARKER = "spectra vista sig data"

#: The line that starts the numeric block.
DATA_MARKER = "data="

#: Number of data columns.
COLUMNS = ("wavelength", "reference", "target", "reflectance")

#: The axis unit of the wavelength column.
X_UNIT = "nm"

#: The producer recorded in provenance.
PRODUCER = "Spectra Vista SVC / GER"

#: A metadata key prefix for the raw header.
METADATA_PREFIX = "svc"
