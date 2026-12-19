"""ENVI spectral library plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .reader import detect, parse_header, read_sli

plugin = FormatPlugin(
    name="envi-sli",
    vendor="ENVI",
    extensions=(".sli",),
    magic=(),
    detector=detect,
    reader=read_sli,
    writer=None,
    description="ENVI spectral libraries (.sli with .hdr)",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["detect", "parse_header", "plugin", "read_sli"]
