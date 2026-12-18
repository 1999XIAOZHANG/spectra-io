"""EMSA/MAS MSA (ISO 22029) plugin for spectra-io."""

from __future__ import annotations

from spectra_io import FormatPlugin

from .reader import detect, parse_msa, read_msa

plugin = FormatPlugin(
    name="emsa-msa",
    vendor="EMSA / MAS",
    extensions=(".msa",),
    magic=(),
    detector=detect,
    reader=read_msa,
    writer=None,
    description="EMSA/MAS ASCII spectra (ISO 22029)",
)

__all__ = ["detect", "parse_msa", "plugin", "read_msa"]
