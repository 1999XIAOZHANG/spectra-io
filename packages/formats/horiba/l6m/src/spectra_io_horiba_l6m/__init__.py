"""Horiba LabSpec 6 ``.l6m`` plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import EXTENSIONS, MAGIC
from .reader import detect, read_l6m

plugin = FormatPlugin(
    name="horiba-l6m",
    vendor="Horiba",
    extensions=EXTENSIONS,
    magic=MAGIC,
    detector=detect,
    reader=read_l6m,
    writer=None,
    description="Horiba LabSpec 6 binary Raman maps",
    priority=PRIORITY_FORMAT_MAGIC,
    experimental=True,
)

__all__ = ["detect", "plugin", "read_l6m"]
