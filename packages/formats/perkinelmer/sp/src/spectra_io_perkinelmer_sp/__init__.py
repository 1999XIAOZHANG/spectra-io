"""PerkinElmer .sp plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import MAGIC_BINARY
from .reader import detect, read_perkinelmer_sp

plugin = FormatPlugin(
    name="perkinelmer-sp",
    vendor="PerkinElmer",
    extensions=(".sp",),
    magic=(MAGIC_BINARY,),
    detector=detect,
    reader=read_perkinelmer_sp,
    writer=None,
    description="PerkinElmer Spectrum .sp files (binary and ASCII variants)",
    priority=PRIORITY_FORMAT_MAGIC,
    experimental=True,
)

__all__ = ["detect", "plugin", "read_perkinelmer_sp"]
