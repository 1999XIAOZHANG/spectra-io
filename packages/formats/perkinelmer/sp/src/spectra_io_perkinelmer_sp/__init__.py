"""PerkinElmer .sp plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import MAGIC_ASCII, MAGIC_BINARY
from .reader import read_perkinelmer_sp

plugin = FormatPlugin(
    name="perkinelmer-sp",
    vendor="PerkinElmer",
    extensions=(".sp",),
    magic=(MAGIC_BINARY, MAGIC_ASCII),
    reader=read_perkinelmer_sp,
    writer=None,
    description="PerkinElmer Spectrum .sp files (binary and ASCII variants)",
    priority=PRIORITY_FORMAT_MAGIC,
    experimental=True,
)

__all__ = ["plugin", "read_perkinelmer_sp"]
