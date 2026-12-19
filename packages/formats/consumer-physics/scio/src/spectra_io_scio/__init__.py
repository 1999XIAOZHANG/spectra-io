"""Consumer Physics SCiO plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .reader import detect, parse_scio, read_scio

plugin = FormatPlugin(
    name="scio",
    vendor="Consumer Physics",
    extensions=(".csv",),
    magic=(),
    detector=detect,
    reader=read_scio,
    writer=None,
    description="Consumer Physics SCiO CSV exports",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["detect", "parse_scio", "plugin", "read_scio"]
