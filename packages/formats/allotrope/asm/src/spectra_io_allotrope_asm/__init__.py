"""Allotrope Simple Model (ASM) writer plugin for spectra-io.

The plugin only writes: ASM is a JSON envelope for analytical results, so a
file carries no signature that would be safe to claim on read. The primary
extension is ``.asm.json``; ``write_dataset(..., format="allotrope-asm")`` also
works for any other file name.
"""

from __future__ import annotations

from spectra_io import PRIORITY_EXTENSION_ONLY, FormatPlugin

from .constants import EXTENSIONS
from .writer import build_asm, write_asm

plugin = FormatPlugin(
    name="allotrope-asm",
    vendor="Allotrope Foundation",
    extensions=EXTENSIONS,
    writer=write_asm,
    description="Allotrope Simple Model JSON export (.asm.json)",
    priority=PRIORITY_EXTENSION_ONLY,
    experimental=True,
)

__all__ = ["build_asm", "plugin", "write_asm"]
