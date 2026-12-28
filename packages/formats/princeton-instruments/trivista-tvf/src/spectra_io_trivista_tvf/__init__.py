"""TriVista ``.tvf`` plugin for spectra-io.

The plugin reads the XML measurement files written by VistaControl for
TriVista spectrometers. The binary ``.tvb`` variant is out of scope.
"""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_trivista_tvf, read_trivista_tvf

plugin = FormatPlugin(
    name="trivista-tvf",
    vendor="Teledyne Princeton Instruments",
    extensions=EXTENSIONS,
    reader=read_trivista_tvf,
    detector=detect,
    description="TriVista VistaControl XML spectra (.tvf)",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["parse_trivista_tvf", "plugin", "read_trivista_tvf"]
