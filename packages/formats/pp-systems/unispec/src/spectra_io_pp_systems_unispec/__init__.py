"""PP Systems UniSpec plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_unispec, read_unispec

plugin = FormatPlugin(
    name="pp-systems-unispec",
    vendor="PP Systems",
    extensions=EXTENSIONS,
    magic=(),
    detector=detect,
    reader=read_unispec,
    writer=None,
    description="PP Systems UniSpec SC / DC axis-first field spectra",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["detect", "parse_unispec", "plugin", "read_unispec"]
