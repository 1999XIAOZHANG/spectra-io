"""Axis-first spectral text table plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_GENERIC_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_spectral_table, read_spectral_table, signal_kind

plugin = FormatPlugin(
    name="spectral-table",
    vendor="generic",
    extensions=EXTENSIONS,
    magic=(),
    detector=detect,
    reader=read_spectral_table,
    writer=None,
    description="axis-first spectral text tables (vendor neutral)",
    priority=PRIORITY_GENERIC_DETECTOR,
    experimental=True,
)

__all__ = [
    "EXTENSIONS",
    "parse_spectral_table",
    "plugin",
    "read_spectral_table",
    "signal_kind",
]
