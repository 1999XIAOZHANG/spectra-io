"""Constants of the Si-Ware NeoSpectra CSV exports.

NeoSpectra data arrives through open tabular exports: an axis-first wavelength
table or a wide Open Soil Spectral Library (OSSL) matrix. The XLSX variant is
handled by the Excel plugin and is outside this text-only package.
"""

from __future__ import annotations

#: File extensions this reader claims.
EXTENSIONS = (".csv",)

#: Marker strings that identify a NeoSpectra / OSSL export.
MARKERS = (
    "neospectra",
    "si-ware",
    "siware",
    "open soil spectral library",
    "id.layer_uuid_txt",
)

#: Marker strings owned by ``spectra-io-siware-api``. A companion API stream
#: also contains ``Si-Ware``, so without this exclusion both content detectors
#: would claim it with equal evidence and ``read_dataset`` would raise
#: ``AmbiguousFormatError``.
API_MARKERS = ("si-ware api", "spectro inc", "neospectra api")

#: The producer recorded in provenance.
PRODUCER = "Si-Ware NeoSpectra"

#: A metadata key prefix for the parsed preamble.
METADATA_PREFIX = "siware"
