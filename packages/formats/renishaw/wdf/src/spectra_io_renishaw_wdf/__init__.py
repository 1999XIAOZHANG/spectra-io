"""Renishaw WiRE .wdf plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import MAGIC
from .reader import read_wdf

plugin = FormatPlugin(
    name="renishaw-wdf",
    vendor="Renishaw",
    extensions=(".wdf",),
    magic=(MAGIC,),
    reader=read_wdf,
    writer=None,
    description="Renishaw WiRE .wdf containers (single spectra and maps)",
    priority=PRIORITY_FORMAT_MAGIC,
    experimental=True,
)

__all__ = ["MAGIC", "plugin", "read_wdf"]
