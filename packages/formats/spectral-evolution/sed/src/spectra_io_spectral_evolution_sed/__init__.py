"""Spectral Evolution .sed plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .reader import detect, parse_sed, read_sed, signal_kind

plugin = FormatPlugin(
    name="spectral-evolution-sed",
    vendor="Spectral Evolution",
    extensions=(".sed",),
    magic=(),
    detector=detect,
    reader=read_sed,
    writer=None,
    description="Spectral Evolution ASCII exports (.sed)",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["detect", "parse_sed", "plugin", "read_sed", "signal_kind"]
