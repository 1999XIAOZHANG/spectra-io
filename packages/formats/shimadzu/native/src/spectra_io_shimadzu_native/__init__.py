"""Shimadzu native ``.spc`` plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, read_shimadzu_spectrum

plugin = FormatPlugin(
    name="shimadzu-native",
    vendor="Shimadzu",
    extensions=EXTENSIONS,
    magic=(),
    detector=detect,
    reader=read_shimadzu_spectrum,
    writer=None,
    description="Shimadzu UVProbe native .spc spectra (OLE2 compound documents and flat records)",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["detect", "plugin", "read_shimadzu_spectrum"]
