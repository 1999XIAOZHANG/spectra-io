"""Constants of the Ocean Optics / Ocean Insight ASCII exports.

SpectraSuite, OceanView, OOIBase32, Jaz and CRAIC write a banner-keyed text
file with a ``>>>>>Begin … Data<<<<<`` numeric block. Jaz files carry the
``W/D/R/S/P`` columns; SpectraSuite and OceanView carry wavelength/value pairs.
The binary ``.ProcSpec`` archive is a separate plugin package.
"""

from __future__ import annotations

#: File extensions this reader claims.
EXTENSIONS = (".txt", ".csv", ".jaz", ".jazirrad", ".transmission")

#: Banner strings that identify an Ocean Optics text export.
MARKERS = (
    "spectrasuite data file",
    "ooibase32",
    "jaz data file",
    "jaz absolute irradiance file",
    "ocean optics",
    "oceanview",
    "craic",
)

#: The start marker of the numeric block.
DATA_START = ">>>>>Begin"
DATA_END = ">>>>>End"

#: Jaz multichannel column count.
JAZ_COLUMNS = 5

#: The producer recorded in provenance.
PRODUCER = "Ocean Optics / Ocean Insight"

#: A metadata key prefix for the vendor preamble.
METADATA_PREFIX = "ocean"

#: Signal name by data-block label fragment.
SIGNAL_KINDS = (
    ("irradiance", "irradiance"),
    ("absorbance", "absorbance"),
    ("transmission", "transmittance"),
    ("transmittance", "transmittance"),
    ("reflectance", "reflectance"),
    ("raw", "raw_counts"),
    ("dark", "dark_reference"),
    ("reference", "white_reference"),
    ("spectral", "processed"),
    ("processed", "processed"),
)
