"""MFR-7 / MFRSR sun photometer plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_mfr_sun_photometer, read_mfr_sun_photometer

plugin = FormatPlugin(
    name="mfr-sun-photometer",
    vendor="Solar Light / YES Inc.",
    extensions=EXTENSIONS,
    magic=(),
    detector=detect,
    reader=read_mfr_sun_photometer,
    writer=None,
    description="MFR-7 / MFRSR fixed-channel text exports",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = [
    "EXTENSIONS",
    "detect",
    "parse_mfr_sun_photometer",
    "plugin",
    "read_mfr_sun_photometer",
]
