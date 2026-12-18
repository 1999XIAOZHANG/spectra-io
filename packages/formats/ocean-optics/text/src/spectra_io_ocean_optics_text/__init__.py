"""Ocean Optics / Ocean Insight text plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_ocean_optics_text, read_ocean_optics_text

plugin = FormatPlugin(
    name="ocean-optics-text",
    vendor="Ocean Optics / Ocean Insight",
    extensions=EXTENSIONS,
    magic=(),
    detector=detect,
    reader=read_ocean_optics_text,
    writer=None,
    description="Ocean Optics / Ocean Insight ASCII exports",
    priority=PRIORITY_VENDOR_DETECTOR,
)

__all__ = [
    "EXTENSIONS",
    "detect",
    "parse_ocean_optics_text",
    "plugin",
    "read_ocean_optics_text",
]
