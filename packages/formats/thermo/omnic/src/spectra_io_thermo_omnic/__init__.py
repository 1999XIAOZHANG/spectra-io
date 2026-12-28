"""Thermo Fisher OMNIC plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import SIGNATURE_SPA, SIGNATURE_SRS
from .reader import read_omnic

plugin = FormatPlugin(
    name="thermo-omnic",
    vendor="Thermo Fisher",
    extensions=(".spa", ".spg", ".srs"),
    magic=(SIGNATURE_SPA, SIGNATURE_SRS),
    reader=read_omnic,
    writer=None,
    description="OMNIC single spectra, groups and series (.spa, .spg, .srs, .srsx)",
    priority=PRIORITY_FORMAT_MAGIC,
    experimental=True,
)

__all__ = ["plugin", "read_omnic"]
