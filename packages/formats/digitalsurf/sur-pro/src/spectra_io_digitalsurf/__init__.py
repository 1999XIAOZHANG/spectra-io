"""Digital Surf MountainsMap SUR/PRO plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import EXTENSIONS, SIGNATURES
from .reader import parse_comment, read_digitalsurf

plugin = FormatPlugin(
    name="digitalsurf",
    vendor="Digital Surf",
    extensions=EXTENSIONS,
    magic=SIGNATURES,
    reader=read_digitalsurf,
    description="Digital Surf MountainsMap SUR/PRO spectra, maps and surfaces",
    priority=PRIORITY_FORMAT_MAGIC,
    experimental=True,
)

__all__ = ["SIGNATURES", "parse_comment", "plugin", "read_digitalsurf"]
