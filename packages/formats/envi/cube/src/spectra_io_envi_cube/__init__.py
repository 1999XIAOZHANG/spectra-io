"""ENVI hyperspectral cube and ERDAS LAN plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import LAN_MAGIC
from .reader import detect, parse_header, read_cube, read_envi, read_lan

plugin = FormatPlugin(
    name="envi-cube",
    vendor="ENVI / ERDAS",
    extensions=(".dat", ".img", ".lan"),
    magic=(LAN_MAGIC,),
    detector=detect,
    reader=read_cube,
    writer=None,
    description="ENVI hyperspectral cubes (.dat/.img with .hdr) and ERDAS LAN images",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["detect", "parse_header", "plugin", "read_cube", "read_envi", "read_lan"]
