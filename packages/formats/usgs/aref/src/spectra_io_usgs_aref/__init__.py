"""USGS AREF plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .reader import detect, parse_aref, read_aref

plugin = FormatPlugin(
    name="usgs-aref",
    vendor="USGS",
    extensions=(".txt", ".asc"),
    magic=(),
    detector=detect,
    reader=read_aref,
    writer=None,
    description="USGS AREF single column reflectance dumps",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["detect", "parse_aref", "plugin", "read_aref"]
