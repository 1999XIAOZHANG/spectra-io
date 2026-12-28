"""Spectra Vista / GER SIG plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_svc_ger_sig, read_svc_ger_sig

plugin = FormatPlugin(
    name="svc-ger-sig",
    vendor="Spectra Vista (SVC) / GER",
    extensions=EXTENSIONS,
    magic=(),
    detector=detect,
    reader=read_svc_ger_sig,
    writer=None,
    description="Spectra Vista / GER SIG ASCII exports",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["EXTENSIONS", "detect", "parse_svc_ger_sig", "plugin", "read_svc_ger_sig"]
