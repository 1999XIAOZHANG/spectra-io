"""MATLAB MAT v5/v7/v7.3 and RData plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import (
    EXTENSIONS,
    GZIP_SIGNATURE,
    HDF5_SIGNATURE,
    HDF5_SIGNATURE_OFFSETS,
    MAT_SIGNATURE,
    RDATA_SIGNATURES,
)
from .reader import read_matlab


def _is_hdf5(head: bytes) -> bool:
    """True when the HDF5 superblock signature is at offset 0 or 512."""
    return any(
        head[offset : offset + len(HDF5_SIGNATURE)] == HDF5_SIGNATURE
        for offset in HDF5_SIGNATURE_OFFSETS
    )


def _detect(head: bytes, suffix: str) -> bool:
    """Claim MAT v5/v7 and v7.3 by content, RData by its serialization header.

    MAT v7.3 has no MAT signature: the file is an HDF5 document, so the
    extension is required before routing it to the h5py reader.
    """
    if head.startswith(MAT_SIGNATURE):
        return True
    lowered = suffix.lower()
    if _is_hdf5(head):
        return lowered == ".mat"
    if lowered in {".rdata", ".rda"}:
        return head.startswith(GZIP_SIGNATURE) or head.startswith(RDATA_SIGNATURES)
    return False


plugin = FormatPlugin(
    name="matlab",
    vendor="MATLAB / R",
    extensions=EXTENSIONS,
    magic=(MAT_SIGNATURE,),
    reader=read_matlab,
    description="MATLAB MAT v5/v7, MAT v7.3 (h5py extra) and RData numeric datasets",
    priority=PRIORITY_FORMAT_MAGIC,
    detector=_detect,
    experimental=True,
)

__all__ = ["plugin", "read_matlab"]
