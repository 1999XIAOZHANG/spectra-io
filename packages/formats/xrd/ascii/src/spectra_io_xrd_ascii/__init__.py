"""XRD ASCII plugin for spectra-io.

Four suffixes share one reader because they are the same data in different
wrappers: a numeric angle/intensity table. The detector only claims a file when
its content is a diffraction pattern, so a generic CSV table is never taken
over.
"""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_xrd_ascii, read_xrd_ascii

plugin = FormatPlugin(
    name="xrd-ascii",
    vendor="Bruker AXS / Rigaku / PANalytical (XRD ASCII exports)",
    extensions=EXTENSIONS,
    reader=read_xrd_ascii,
    detector=detect,
    description="XRD ASCII patterns (.xy, .xye, .ras, .uxd)",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["EXTENSIONS", "detect", "parse_xrd_ascii", "plugin", "read_xrd_ascii"]
