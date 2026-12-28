"""Wide spectral matrix plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_GENERIC_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import detect, parse_spectral_matrix, read_spectral_matrix

plugin = FormatPlugin(
    name="spectral-matrix",
    vendor="Generic / Foss / Metrohm / VIAVI",
    extensions=EXTENSIONS,
    magic=(),
    detector=detect,
    reader=read_spectral_matrix,
    writer=None,
    description="wide one-spectrum-per-row spectral text matrices",
    priority=PRIORITY_GENERIC_DETECTOR,
    experimental=True,
)

__all__ = ["EXTENSIONS", "detect", "parse_spectral_matrix", "plugin", "read_spectral_matrix"]
