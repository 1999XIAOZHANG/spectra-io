"""VIAVI MicroNIR CSV export plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_viavi_micronir_csv, read_viavi_micronir_csv

plugin = FormatPlugin(
    name="viavi-micronir-csv",
    vendor="VIAVI Solutions",
    extensions=EXTENSIONS,
    magic=(),
    detector=detect,
    reader=read_viavi_micronir_csv,
    writer=None,
    description="VIAVI MicroNIR CSV spectral matrix exports",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = [
    "EXTENSIONS",
    "detect",
    "parse_viavi_micronir_csv",
    "plugin",
    "read_viavi_micronir_csv",
]
