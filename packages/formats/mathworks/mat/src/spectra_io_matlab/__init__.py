"""MATLAB MAT v5/v7 and RData plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import EXTENSIONS, GZIP_SIGNATURE, MAT_SIGNATURE, RDATA_SIGNATURES
from .reader import read_matlab


def _detect(head: bytes, suffix: str) -> bool:
    """Claim MAT v5/v7 by header and RData by its serialization header."""
    if head.startswith(MAT_SIGNATURE):
        return True
    lowered = suffix.lower()
    if lowered in {".rdata", ".rda"}:
        return head.startswith(GZIP_SIGNATURE) or head.startswith(RDATA_SIGNATURES)
    return False


plugin = FormatPlugin(
    name="matlab",
    vendor="MATLAB / R",
    extensions=EXTENSIONS,
    magic=(MAT_SIGNATURE,),
    reader=read_matlab,
    description="MATLAB MAT v5/v7 and RData numeric datasets",
    priority=PRIORITY_FORMAT_MAGIC,
    detector=_detect,
)

__all__ = ["plugin", "read_matlab"]
