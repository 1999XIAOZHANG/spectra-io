"""Ocean Optics ``.ProcSpec`` plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, read_procspec

plugin = FormatPlugin(
    name="ocean-optics-procspec",
    vendor="Ocean Optics",
    extensions=EXTENSIONS,
    magic=(),
    detector=detect,
    reader=read_procspec,
    writer=None,
    description="Ocean Optics / OceanView .ProcSpec binary archives",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["detect", "plugin", "read_procspec"]
