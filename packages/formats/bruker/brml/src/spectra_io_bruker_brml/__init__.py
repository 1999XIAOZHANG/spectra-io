"""Bruker AXS BRML plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .reader import detect, read_brml

plugin = FormatPlugin(
    name="bruker-brml",
    vendor="Bruker AXS",
    extensions=(".brml",),
    magic=(),
    detector=detect,
    reader=read_brml,
    writer=None,
    description="Bruker BRML powder diffraction (ZIP or RawData XML container)",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["detect", "plugin", "read_brml"]
