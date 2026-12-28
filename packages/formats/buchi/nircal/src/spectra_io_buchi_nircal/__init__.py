"""BUCHI NIRCal plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import EXTENSIONS, MAGIC
from .reader import read_nircal

plugin = FormatPlugin(
    name="buchi-nircal",
    vendor="BUCHI",
    extensions=EXTENSIONS,
    magic=MAGIC,
    reader=read_nircal,
    description="BUCHI NIRCal .nir project spectra",
    priority=PRIORITY_FORMAT_MAGIC,
    experimental=True,
)

__all__ = ["plugin", "read_nircal"]
