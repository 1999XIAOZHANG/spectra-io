"""Raman Open Database (ROD) plugin for spectra-io.

ROD is a public domain collection of measured Raman spectra distributed as CIF
2.0 text files. The plugin reads the spectrum loop and the measurement metadata
and ignores the crystallographic content.
"""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_rod, read_rod

plugin = FormatPlugin(
    name="raman-open-database",
    vendor="Raman Open Database",
    extensions=EXTENSIONS,
    reader=read_rod,
    detector=detect,
    description="Raman spectra from the Raman Open Database (CIF text)",
    priority=PRIORITY_VENDOR_DETECTOR,
)

__all__ = ["parse_rod", "plugin", "read_rod"]
