"""Avantes binary plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import EXTENSIONS, MAGIC
from .reader import detect, read_avantes_binary

plugin = FormatPlugin(
    name="avantes-binary",
    vendor="Avantes",
    extensions=EXTENSIONS,
    magic=MAGIC,
    detector=detect,
    reader=read_avantes_binary,
    writer=None,
    description="Avantes AvaSoft binary spectra (AvaSoft 6/7 legacy and AvaSoft 8)",
    priority=PRIORITY_FORMAT_MAGIC,
    experimental=True,
)

__all__ = ["detect", "plugin", "read_avantes_binary"]
