"""Thermo Fisher OMNIC plugin for spectra-io."""

from __future__ import annotations

from spectra_io import FormatPlugin

from .constants import SIGNATURE_SPA
from .reader import read_omnic

plugin = FormatPlugin(
    name="thermo-omnic",
    vendor="Thermo Fisher",
    extensions=(".spa",),
    magic=(SIGNATURE_SPA,),
    reader=read_omnic,
    writer=None,
    description="OMNIC single spectrum files (.spa)",
)

__all__ = ["plugin", "read_omnic"]
