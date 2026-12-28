"""Microtops / AERONET MAN sun photometer plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_microtops_sun_photometer, read_microtops_sun_photometer

plugin = FormatPlugin(
    name="microtops-sun-photometer",
    vendor="Solar Light / YES Inc.",
    extensions=EXTENSIONS,
    magic=(),
    detector=detect,
    reader=read_microtops_sun_photometer,
    writer=None,
    description="Microtops and AERONET MAN sun photometer text exports",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = [
    "EXTENSIONS",
    "detect",
    "parse_microtops_sun_photometer",
    "plugin",
    "read_microtops_sun_photometer",
]
