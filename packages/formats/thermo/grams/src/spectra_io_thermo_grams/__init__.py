"""Thermo Fisher GRAMS / Galactic SPC plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .reader import detect, read_spc
from .writer import render_spc, write_spc

plugin = FormatPlugin(
    name="thermo-grams",
    vendor="Thermo Fisher",
    extensions=(".spc", ".spn"),
    magic=(),
    detector=detect,
    reader=read_spc,
    writer=write_spc,
    description="GRAMS/AI SPC spectra (.spc, .spn)",
    priority=PRIORITY_FORMAT_MAGIC,
    experimental=True,
)

__all__ = ["detect", "plugin", "read_spc", "render_spc", "write_spc"]
