"""Si-Ware / Spectro API plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_siware_api, read_siware_api

plugin = FormatPlugin(
    name="siware-api",
    vendor="Spectro Inc. / Si-Ware",
    extensions=EXTENSIONS,
    magic=(),
    detector=detect,
    reader=read_siware_api,
    writer=None,
    description="Si-Ware / Spectro API JSON and CSV exports",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["EXTENSIONS", "detect", "parse_siware_api", "plugin", "read_siware_api"]
