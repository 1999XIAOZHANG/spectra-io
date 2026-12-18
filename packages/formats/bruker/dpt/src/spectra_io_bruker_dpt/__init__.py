"""Bruker OPUS .dpt plugin for spectra-io."""

from __future__ import annotations

from spectra_io import FormatPlugin

from .reader import detect, parse_dpt, read_dpt

plugin = FormatPlugin(
    name="bruker-dpt",
    vendor="Bruker",
    extensions=(".dpt",),
    magic=(),
    detector=detect,
    reader=read_dpt,
    writer=None,
    description="Bruker OPUS ASCII exports (.dpt)",
)

__all__ = ["detect", "parse_dpt", "plugin", "read_dpt"]
