"""Avantes AvaSoft ASCII plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_WEAK_DETECTOR, FormatPlugin

from .reader import detect, parse_avantes_ascii, read_avantes_ascii

plugin = FormatPlugin(
    name="avantes-ascii",
    vendor="Avantes",
    extensions=(".ttt", ".trt", ".tit", ".tat", ".irr", ".txt"),
    magic=(),
    detector=detect,
    reader=read_avantes_ascii,
    writer=None,
    description="Avantes AvaSoft ASCII exports",
    priority=PRIORITY_WEAK_DETECTOR,
    experimental=True,
)

__all__ = ["detect", "parse_avantes_ascii", "plugin", "read_avantes_ascii"]
