"""AnIML XML plugin for spectra-io.

AnIML (Analytical Information Markup Language) is the ASTM/IUPAC XML standard
for exchanging analytical results. The plugin reads numeric result series and
skips the rest of the document.
"""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_animl, read_animl

plugin = FormatPlugin(
    name="animl",
    vendor="ASTM E13 / IUPAC",
    extensions=EXTENSIONS,
    reader=read_animl,
    detector=detect,
    description="AnIML XML analytical results",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["parse_animl", "plugin", "read_animl"]
