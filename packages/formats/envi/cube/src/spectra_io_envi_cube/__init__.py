"""ENVI hyperspectral cube and ERDAS LAN plugin for spectra-io."""

from __future__ import annotations

from pathlib import Path

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import LAN_MAGIC
from .reader import detect, parse_header, read_cube, read_envi, read_lan


def read_cube_lazy(path: Path | str):
    """Read an ENVI cube through its memory-mapped band view."""
    return read_cube(path, lazy=True)


plugin = FormatPlugin(
    name="envi-cube",
    vendor="ENVI / ERDAS",
    # ``.dat`` is deliberately absent: it is shared with text exports, so the
    # detector claims only binary payloads instead of competing on the suffix.
    extensions=(".img", ".lan"),
    magic=(LAN_MAGIC,),
    detector=detect,
    reader=read_cube,
    lazy_reader=read_cube_lazy,
    writer=None,
    description=(
        "ENVI hyperspectral cubes (binary .dat/.img payloads with a sibling .hdr) "
        "and ERDAS LAN images"
    ),
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = [
    "detect",
    "parse_header",
    "plugin",
    "read_cube",
    "read_cube_lazy",
    "read_envi",
    "read_lan",
]
