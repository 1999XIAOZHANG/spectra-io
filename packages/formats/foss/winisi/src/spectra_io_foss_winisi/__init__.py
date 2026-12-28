"""FOSS WinISI / ISIscan native plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, read_winisi

plugin = FormatPlugin(
    name="foss-winisi",
    vendor="FOSS",
    extensions=EXTENSIONS,
    magic=(),
    detector=detect,
    reader=read_winisi,
    writer=None,
    description="FOSS WinISI / ISIscan native .nir and .cal spectra",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["detect", "plugin", "read_winisi"]
