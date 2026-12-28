"""Felix Instruments F-750 CSV plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_felix_f750, read_felix_f750

plugin = FormatPlugin(
    name="felix-f750",
    vendor="Felix Instruments / CID Bio-Science",
    extensions=EXTENSIONS,
    magic=(),
    detector=detect,
    reader=read_felix_f750,
    writer=None,
    description="Felix F-750 DataViewer wide CSV exports",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["EXTENSIONS", "detect", "parse_felix_f750", "plugin", "read_felix_f750"]
