"""Si-Ware NeoSpectra CSV plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_siware_neospectra, read_siware_neospectra

plugin = FormatPlugin(
    name="siware-neospectra",
    vendor="Si-Ware",
    extensions=EXTENSIONS,
    magic=(),
    detector=detect,
    reader=read_siware_neospectra,
    writer=None,
    description="Si-Ware NeoSpectra CSV exports",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = [
    "EXTENSIONS",
    "detect",
    "parse_siware_neospectra",
    "plugin",
    "read_siware_neospectra",
]
