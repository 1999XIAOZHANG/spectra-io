"""FOSS NSAS / Rapitec ``.DA`` plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, read_nsas_da

plugin = FormatPlugin(
    name="foss-nsas-da",
    vendor="FOSS",
    extensions=EXTENSIONS,
    magic=(),
    detector=detect,
    reader=read_nsas_da,
    writer=None,
    description="FOSS NIRSystems / Rapitec NSAS .DA spectra with optional .CN references",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["detect", "plugin", "read_nsas_da"]
