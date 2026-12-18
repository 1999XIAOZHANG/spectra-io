"""Generic NetCDF plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import CDF_MAGIC, EXTENSIONS, HDF5_SIGNATURE, HDF5_SIGNATURE_OFFSETS
from .reader import read_netcdf


def _detect(head: bytes, suffix: str) -> bool:
    """Claim classic NetCDF by its magic and NetCDF-4 by HDF5 plus the suffix.

    NetCDF-4 has no magic of its own: the file *is* an HDF5 document. The
    extension is what separates it from a MAT v7.3 file or a plain HDF5 file.
    """
    if head.startswith(CDF_MAGIC):
        return True
    if suffix.lower() not in EXTENSIONS:
        return False
    return any(
        head[offset : offset + len(HDF5_SIGNATURE)] == HDF5_SIGNATURE
        for offset in HDF5_SIGNATURE_OFFSETS
    )


plugin = FormatPlugin(
    name="netcdf",
    vendor="Vendor-neutral",
    extensions=EXTENSIONS,
    magic=CDF_MAGIC,
    detector=_detect,
    reader=read_netcdf,
    description="NetCDF classic (stdlib) and NetCDF-4 (h5py extra) datasets",
    priority=PRIORITY_FORMAT_MAGIC,
)

__all__ = ["plugin", "read_netcdf"]
