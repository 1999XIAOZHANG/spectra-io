"""JEOL Delta JDF plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import EXTENSIONS, MAGIC
from .reader import read_jeol_jdf

plugin = FormatPlugin(
    name="jeol-jdf",
    vendor="JEOL",
    extensions=EXTENSIONS,
    magic=MAGIC,
    reader=read_jeol_jdf,
    writer=None,
    description="JEOL Delta JDF 1D time-domain FID (JEOL.NMR container)",
    priority=PRIORITY_FORMAT_MAGIC,
    experimental=True,
)

__all__ = ["MAGIC", "plugin", "read_jeol_jdf"]
