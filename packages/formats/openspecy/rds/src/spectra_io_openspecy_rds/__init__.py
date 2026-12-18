"""OpenSpecy ``.rds`` spectral objects plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_openspecy_rds, read_openspecy_rds

plugin = FormatPlugin(
    name="openspecy-rds",
    vendor="OpenSpecy (R)",
    extensions=EXTENSIONS,
    magic=(),
    reader=read_openspecy_rds,
    writer=None,
    description="OpenSpecy Raman and (FT)IR spectra serialized with saveRDS()",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
    detector=detect,
)

__all__ = ["detect", "parse_openspecy_rds", "plugin", "read_openspecy_rds"]
