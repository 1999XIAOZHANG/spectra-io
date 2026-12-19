"""Rigaku SmartLab ``.rasx`` plugin for spectra-io.

``.rasx`` is a ZIP container, not the ASCII ``.ras`` format. The two suffixes
are separate formats on purpose: ``xrd-ascii`` owns ``.ras`` and this plugin
owns ``.rasx``, so neither reader can steal the other's files.
"""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, read_rigaku_rasx

plugin = FormatPlugin(
    name="rigaku-rasx",
    vendor="Rigaku",
    extensions=EXTENSIONS,
    reader=read_rigaku_rasx,
    detector=detect,
    description="Rigaku SmartLab .rasx ZIP archive (root.xml + Data*/Profile*.txt)",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["EXTENSIONS", "detect", "plugin", "read_rigaku_rasx"]
