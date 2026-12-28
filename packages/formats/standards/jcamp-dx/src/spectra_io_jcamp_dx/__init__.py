"""JCAMP-DX plugin for spectra-io.

JCAMP-DX is the open standard this project uses as its reference output format:
every reader can be converted to it, and it is understood by every major
spectroscopy tool.
"""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import EXTENSIONS, MAGIC
from .detect import detect
from .reader import parse_jcamp_dx, read_jcamp_dx
from .writer import render_jcamp_dx, write_jcamp_dx

plugin = FormatPlugin(
    name="jcamp-dx",
    vendor="open standard",
    extensions=EXTENSIONS,
    magic=MAGIC,
    detector=detect,
    reader=read_jcamp_dx,
    writer=write_jcamp_dx,
    description="JCAMP-DX spectra (open standard)",
    priority=PRIORITY_FORMAT_MAGIC,
)

__all__ = [
    "detect",
    "parse_jcamp_dx",
    "plugin",
    "read_jcamp_dx",
    "render_jcamp_dx",
    "write_jcamp_dx",
]
