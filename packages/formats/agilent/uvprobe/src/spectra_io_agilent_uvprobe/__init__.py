"""Agilent UV-Probe plugin for spectra-io."""

from __future__ import annotations

from spectra_io import FormatPlugin

from .constants import X_UNIT
from .reader import read_uvprobe

plugin = FormatPlugin(
    name="agilent-uvprobe",
    vendor="Agilent",
    extensions=(".kin",),
    magic=(),
    reader=read_uvprobe,
    writer=None,
    description="Agilent UV-Probe kinetic measurements (.kin, OLE2 container)",
)

__all__ = ["X_UNIT", "plugin", "read_uvprobe"]
