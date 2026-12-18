"""Constants of The Unscrambler CSV export.

The Unscrambler can export non-design data as a wide CSV matrix. The native
``.00D`` binary revision 35 is a container format and is outside this
text-only package; see the format document for the documented gap.
"""

from __future__ import annotations

#: File extensions this reader claims.
EXTENSIONS = (".csv",)

#: Marker strings that identify an Unscrambler export.
MARKERS = ("the unscrambler", "unscrambler", "camo")

#: The producer recorded in provenance.
PRODUCER = "CAMO The Unscrambler"

#: A metadata key prefix for the parsed preamble.
METADATA_PREFIX = "unscrambler"
