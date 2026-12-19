"""SPECS SpecsLab 2 XML plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_specs_xml, read_specs_xml

plugin = FormatPlugin(
    name="specs-xml",
    vendor="SPECS",
    extensions=EXTENSIONS,
    magic=(),
    detector=detect,
    reader=read_specs_xml,
    description="SPECS SpecsLab 2 XPS region data (CORBA XMLSerializer2 document)",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["detect", "parse_specs_xml", "plugin", "read_specs_xml"]
