"""Bruker AXS RAW v4 plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import EXTENSIONS, MAGIC
from .reader import build_dataset, parse_raw, read_bruker_raw

plugin = FormatPlugin(
    name="bruker-xrd-raw",
    vendor="Bruker AXS",
    extensions=EXTENSIONS,
    magic=MAGIC,
    reader=read_bruker_raw,
    writer=None,
    description="Bruker AXS RAW v4 (RAW4.00) single-axis theta-2theta powder diffraction",
    priority=PRIORITY_FORMAT_MAGIC,
    experimental=True,
)

__all__ = ["MAGIC", "build_dataset", "parse_raw", "plugin", "read_bruker_raw"]
