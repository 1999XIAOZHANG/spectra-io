"""JASCO .jws plugin for spectra-io."""

from __future__ import annotations

from spectra_io import OLE2, PRIORITY_CONTAINER, FormatPlugin

from .reader import read_jws

plugin = FormatPlugin(
    name="jasco-jws",
    vendor="JASCO",
    extensions=(".jws",),
    magic=(),
    container=OLE2,
    reader=read_jws,
    writer=None,
    description="JASCO .jws measurements (OLE2 compound document)",
    priority=PRIORITY_CONTAINER,
    experimental=True,
)

__all__ = ["plugin", "read_jws"]
