"""Constants of the MFR-7 sun photometer text export.

An ``.OUT`` file starts with a ``MFR-7 Sun Photometer`` title and site lines,
then a ``Record`` header whose fixed filter columns are named
``Channel_<nm>``. Every following row is one observation.
"""

from __future__ import annotations

#: File extensions this reader claims.
EXTENSIONS = (".out", ".csv")

#: Marker strings that identify an MFR export.
MARKERS = ("mfr-7 sun photometer", "mfr sun photometer", "mfr-7", "mfrsr")

#: The prefix of a filter channel column.
CHANNEL_PREFIX = "channel"

#: The producer recorded in provenance.
PRODUCER = "Solar Light / YES Inc. MFR-7"

#: A metadata key prefix for header and row fields.
METADATA_PREFIX = "mfr"
