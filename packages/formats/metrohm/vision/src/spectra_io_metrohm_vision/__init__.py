"""Metrohm Vision / Vision Air CSV plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_metrohm_vision, read_metrohm_vision

plugin = FormatPlugin(
    name="metrohm-vision",
    vendor="Metrohm",
    extensions=EXTENSIONS,
    magic=(),
    detector=detect,
    reader=read_metrohm_vision,
    writer=None,
    description="Metrohm Vision / Vision Air CSV spectral exports",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = [
    "EXTENSIONS",
    "detect",
    "parse_metrohm_vision",
    "plugin",
    "read_metrohm_vision",
]
