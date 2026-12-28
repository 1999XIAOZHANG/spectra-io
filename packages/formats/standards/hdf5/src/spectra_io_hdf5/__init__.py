"""Generic HDF5 plugin for spectra-io."""

from __future__ import annotations

from pathlib import Path

from spectra_io import PRIORITY_CONTAINER, FormatPlugin

from .constants import EXTENSIONS, HDF5_SIGNATURE, SIGNATURE_OFFSETS
from .reader import read_hdf5


def has_hdf5_signature(head: bytes) -> bool:
    """True when the superblock signature sits at offset 0 or 512.

    HDF5 files may start with a user block, so byte 0 is not the only place the
    signature can appear.
    """
    for offset in SIGNATURE_OFFSETS:
        if head[offset : offset + len(HDF5_SIGNATURE)] == HDF5_SIGNATURE:
            return True
    return False


def _detect(head: bytes, suffix: str) -> bool:
    """Claim a file only when both the suffix and the container signature agree.

    The signature alone is not enough: MAT v7.3 and NetCDF-4 are HDF5 files, so
    the extension keeps this generic plugin from stealing them.
    """
    if suffix.lower() not in EXTENSIONS:
        return False
    return has_hdf5_signature(head)


def read_hdf5_lazy(path: Path | str):
    """Read with the memory-mapped path, falling back with a stated reason."""
    return read_hdf5(path, lazy=True)


plugin = FormatPlugin(
    name="hdf5",
    vendor="HDF Group",
    extensions=EXTENSIONS,
    detector=_detect,
    reader=read_hdf5,
    lazy_reader=read_hdf5_lazy,
    description="Generic HDF5 numeric datasets (h5py extra)",
    priority=PRIORITY_CONTAINER,
    experimental=True,
)

__all__ = ["has_hdf5_signature", "plugin", "read_hdf5", "read_hdf5_lazy"]
