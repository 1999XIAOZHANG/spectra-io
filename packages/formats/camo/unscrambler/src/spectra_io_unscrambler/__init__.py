"""The Unscrambler CSV plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_unscrambler, read_unscrambler

plugin = FormatPlugin(
    name="unscrambler",
    vendor="CAMO / The Unscrambler",
    extensions=EXTENSIONS,
    magic=(),
    detector=detect,
    reader=read_unscrambler,
    writer=None,
    description="The Unscrambler CSV spectral matrix exports",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["EXTENSIONS", "detect", "parse_unscrambler", "plugin", "read_unscrambler"]
