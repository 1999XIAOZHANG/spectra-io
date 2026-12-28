"""ASD FieldSpec plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import EXTENSIONS, MAGIC
from .reader import read_asd

plugin = FormatPlugin(
    name="asd",
    vendor="ASD",
    extensions=EXTENSIONS,
    magic=MAGIC,
    reader=read_asd,
    description="ASD FieldSpec binary spectra (revisions 1, 6, 7, 8)",
    priority=PRIORITY_FORMAT_MAGIC,
    experimental=True,
)

__all__ = ["plugin", "read_asd"]
