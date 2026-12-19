"""Shimadzu UVProbe plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .reader import EXTENSIONS, detect, parse_uvprobe, read_uvprobe

plugin = FormatPlugin(
    name="shimadzu-uvprobe",
    vendor="Shimadzu",
    extensions=EXTENSIONS,
    magic=(),
    detector=detect,
    reader=read_uvprobe,
    writer=None,
    description="Shimadzu UVProbe ASCII exports",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["EXTENSIONS", "detect", "parse_uvprobe", "plugin", "read_uvprobe"]
