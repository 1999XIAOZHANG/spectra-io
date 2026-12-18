"""Varian / Agilent Cary plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import MAGIC
from .reader import detect, read_cary

plugin = FormatPlugin(
    name="agilent-cary",
    vendor="Varian / Agilent",
    extensions=(".dsw", ".bsw"),
    magic=(MAGIC,),
    detector=detect,
    reader=read_cary,
    writer=None,
    description="Varian/Agilent Cary UV-Vis wavelength scans (.dsw single, .bsw batch)",
    priority=PRIORITY_FORMAT_MAGIC,
    experimental=True,
)

__all__ = ["MAGIC", "detect", "plugin", "read_cary"]
