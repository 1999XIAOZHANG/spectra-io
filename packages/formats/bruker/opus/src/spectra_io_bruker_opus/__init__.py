"""Bruker OPUS plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import MAGIC
from .reader import parse_opus, read_opus

plugin = FormatPlugin(
    name="bruker-opus",
    vendor="Bruker",
    extensions=(".0", ".1", ".2", ".3", ".4", ".5", ".6", ".7", ".8", ".9"),
    magic=(MAGIC,),
    reader=read_opus,
    writer=None,
    description="Bruker OPUS acquisition blocks (.0, .1, ...)",
    priority=PRIORITY_FORMAT_MAGIC,
    experimental=True,
)

__all__ = ["MAGIC", "parse_opus", "plugin", "read_opus"]
