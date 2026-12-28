"""Hamamatsu ITEX ``.img`` plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS, HEADER_SIZE, MAGIC
from .reader import parse_comment, read_hamamatsu


def _detect(head: bytes, suffix: str) -> bool:
    """Claim only ITEX images: the IM signature plus an HPD-TA comment marker."""
    if suffix.lower() not in EXTENSIONS:
        return False
    if not head.startswith(MAGIC) or len(head) < HEADER_SIZE:
        return False
    comment = head[HEADER_SIZE : HEADER_SIZE + 2048]
    return b"[Application]" in comment or b"HPD-TA" in comment


plugin = FormatPlugin(
    name="hamamatsu-img",
    vendor="Hamamatsu",
    extensions=EXTENSIONS,
    detector=_detect,
    reader=read_hamamatsu,
    description="Hamamatsu HPD-TA / HiPic ITEX streak-camera images",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["parse_comment", "plugin", "read_hamamatsu"]
