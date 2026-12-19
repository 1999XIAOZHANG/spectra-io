"""Horiba LabSpec plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .reader import detect, parse_labspec, read_labspec

plugin = FormatPlugin(
    name="horiba-labspec",
    vendor="Horiba",
    extensions=(".txt", ".dat"),
    magic=(),
    detector=detect,
    reader=read_labspec,
    writer=None,
    description="Horiba LabSpec text exports",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["detect", "parse_labspec", "plugin", "read_labspec"]
