"""PANalytical XRDML plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_xrdml, read_xrdml

plugin = FormatPlugin(
    name="xrdml",
    vendor="PANalytical (Malvern Panalytical)",
    extensions=EXTENSIONS,
    reader=read_xrdml,
    detector=detect,
    description="PANalytical XRDML powder diffraction documents",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["EXTENSIONS", "detect", "parse_xrdml", "plugin", "read_xrdml"]
