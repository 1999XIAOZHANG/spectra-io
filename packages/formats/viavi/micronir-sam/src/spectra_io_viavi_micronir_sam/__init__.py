"""VIAVI MicroNIR ``.sam`` plugin for spectra-io.

The container layout is a reverse-engineering result and no vendor file is
committed, so the plugin stays ``experimental`` and never claims verification.
"""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import EXTENSIONS, MAGIC
from .reader import detect, parse_micronir_sam, read_micronir_sam

plugin = FormatPlugin(
    name="viavi-micronir-sam",
    vendor="VIAVI Solutions (MicroNIR)",
    extensions=EXTENSIONS,
    magic=(MAGIC,),
    reader=read_micronir_sam,
    detector=detect,
    description="VIAVI MicroNIR .sam container (synthetic samples only)",
    priority=PRIORITY_FORMAT_MAGIC,
    experimental=True,
)

__all__ = ["EXTENSIONS", "MAGIC", "detect", "parse_micronir_sam", "plugin", "read_micronir_sam"]
