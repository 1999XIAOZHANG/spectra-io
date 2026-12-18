"""Constants of the Metrohm Vision / Vision Air CSV export.

Vision Air writes a wide matrix: an optional title preamble, then a header row
whose numeric columns are wavelengths, with sample identifiers and numeric
properties in front of them. The native project database is not covered.
"""

from __future__ import annotations

#: File extensions this reader claims.
EXTENSIONS = (".csv",)

#: Marker strings that identify a Vision Air export.
MARKERS = ("metrohm", "vision air")

#: The producer recorded in provenance.
PRODUCER = "Metrohm Vision / Vision Air"

#: A metadata key prefix for the parsed preamble.
METADATA_PREFIX = "metrohm"
