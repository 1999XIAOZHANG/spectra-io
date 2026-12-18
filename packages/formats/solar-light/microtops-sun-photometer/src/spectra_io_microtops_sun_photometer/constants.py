"""Constants of the Microtops / AERONET MAN text exports.

Microtops text files carry ``AOT_<nm>`` columns; AERONET Maritime Aerosol
Network exports carry ``AOD_<nm>nm`` columns and an optional ``STD_<nm>nm``
uncertainty block. Both are one observation per row.
"""

from __future__ import annotations

#: File extensions this reader claims.
EXTENSIONS = (".txt", ".csv", ".lev10", ".lev15", ".lev20")

#: Marker strings that identify a Microtops or MAN export.
MARKERS = ("microtops", "maritime aerosol network")

#: Prefixes of an aerosol optical thickness column.
CHANNEL_PREFIXES = ("AOT", "AOD")

#: The producer recorded in provenance.
PRODUCER = "Solar Light Microtops / AERONET MAN"

#: A metadata key prefix for header and row fields.
METADATA_PREFIX = "microtops"
