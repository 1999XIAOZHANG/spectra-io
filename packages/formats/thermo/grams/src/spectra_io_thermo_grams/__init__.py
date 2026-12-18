"""Thermo Fisher GRAMS / Galactic SPC plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import VERSION_NEW_BIG_ENDIAN, VERSION_NEW_LITTLE_ENDIAN, VERSION_OLD
from .reader import read_spc
from .writer import render_spc, write_spc

#: The version byte sits at offset 1, not at the start of the file.
MAGIC = (
    (1, bytes([VERSION_NEW_LITTLE_ENDIAN])),
    (1, bytes([VERSION_NEW_BIG_ENDIAN])),
    (1, bytes([VERSION_OLD])),
)

plugin = FormatPlugin(
    name="thermo-grams",
    vendor="Thermo Fisher",
    extensions=(".spc", ".spn"),
    magic=MAGIC,
    reader=read_spc,
    writer=write_spc,
    description="GRAMS/AI SPC spectra (.spc, .spn)",
    priority=PRIORITY_FORMAT_MAGIC,
)

__all__ = ["MAGIC", "plugin", "read_spc", "render_spc", "write_spc"]
