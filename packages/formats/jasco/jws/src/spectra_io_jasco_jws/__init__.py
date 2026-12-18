"""JASCO .jws plugin for spectra-io."""

from __future__ import annotations

from spectra_io import FormatPlugin

from .constants import OLE_MAGIC
from .reader import read_jws

plugin = FormatPlugin(
    name="jasco-jws",
    vendor="JASCO",
    extensions=(".jws",),
    magic=(OLE_MAGIC,),
    reader=read_jws,
    writer=None,
    description="JASCO .jws measurements (OLE2 compound document)",
)

__all__ = ["plugin", "read_jws"]
