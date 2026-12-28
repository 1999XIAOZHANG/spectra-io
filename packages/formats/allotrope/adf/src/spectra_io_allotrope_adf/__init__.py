"""Allotrope Data Format (ADF) plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS
from .reader import has_hdf5_signature, read_adf


def _detect(head: bytes, suffix: str) -> bool:
    """ADF is HDF5, so require both the .adf suffix and the superblock."""
    if suffix.lower() not in EXTENSIONS:
        return False
    return has_hdf5_signature(head)


plugin = FormatPlugin(
    name="allotrope-adf",
    vendor="Allotrope Foundation",
    extensions=EXTENSIONS,
    detector=_detect,
    reader=read_adf,
    description="Allotrope Data Format data cubes (h5py extra)",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["has_hdf5_signature", "plugin", "read_adf"]
