"""mzML plugin for spectra-io.

The plugin reads the MS1 spectra of an mzML document. Binary arrays are decoded
with the standard library only, so no optional dependency is pulled in. MS2 and
higher levels are skipped on purpose.
"""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_mzml, read_mzml

plugin = FormatPlugin(
    name="mzml",
    vendor="HUPO PSI",
    extensions=EXTENSIONS,
    reader=read_mzml,
    detector=detect,
    description="mzML mass spectra, MS1 level only",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["parse_mzml", "plugin", "read_mzml"]
