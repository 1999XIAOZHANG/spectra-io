"""Horiba LabSpec plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_l6s, parse_labspec, parse_labspec_xml, read_labspec

plugin = FormatPlugin(
    name="horiba-labspec",
    vendor="Horiba",
    extensions=EXTENSIONS,
    magic=(),
    detector=detect,
    reader=read_labspec,
    writer=None,
    description="Horiba LabSpec text, .l6s single-spectrum and XML exports",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = [
    "EXTENSIONS",
    "detect",
    "parse_labspec",
    "parse_labspec_xml",
    "parse_l6s",
    "plugin",
    "read_labspec",
]
