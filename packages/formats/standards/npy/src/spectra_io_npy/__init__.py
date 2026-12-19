"""NumPy .npy plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import MAGIC
from .reader import parse_npy, read_npy
from .writer import render_npy, write_npy

plugin = FormatPlugin(
    name="npy",
    vendor="NumPy",
    extensions=(".npy",),
    magic=(MAGIC,),
    reader=read_npy,
    writer=write_npy,
    description="NumPy .npy arrays",
    priority=PRIORITY_FORMAT_MAGIC,
    experimental=True,
)

__all__ = ["MAGIC", "parse_npy", "plugin", "read_npy", "render_npy", "write_npy"]
