"""FOSS WinISI / ISIscan text export plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_foss_winisi_text, read_foss_winisi_text

plugin = FormatPlugin(
    name="foss-winisi-text",
    vendor="FOSS NIRSystems",
    extensions=EXTENSIONS,
    magic=(),
    detector=detect,
    reader=read_foss_winisi_text,
    writer=None,
    description="FOSS WinISI / ISIscan text and CSV spectral exports",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = [
    "EXTENSIONS",
    "detect",
    "parse_foss_winisi_text",
    "plugin",
    "read_foss_winisi_text",
]
