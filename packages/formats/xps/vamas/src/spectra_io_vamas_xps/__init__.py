"""VAMAS / ISO 14976 XPS plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_vamas, read_vamas

plugin = FormatPlugin(
    name="vamas-xps",
    vendor="VAMAS / ISO 14976 (surface chemical analysis)",
    extensions=EXTENSIONS,
    reader=read_vamas,
    detector=detect,
    description="VAMAS ISO 14976 XPS spectra with per-region signals",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["EXTENSIONS", "detect", "parse_vamas", "plugin", "read_vamas"]
