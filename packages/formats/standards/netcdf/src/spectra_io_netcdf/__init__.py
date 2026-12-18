"""Generic NetCDF plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import CDF_MAGIC, EXTENSIONS, HDF5_SIGNATURE, HDF5_SIGNATURE_OFFSETS
from .reader import read_netcdf

#: Variable names that identify an ANDI/MS mass-spectrometry file. The generic
#: NetCDF reader must not claim those: the dedicated ANDI/MS rejection explains
#: that MS semantics are not implemented yet.
ANDI_MS_MARKERS = (b"mass_values", b"intensity_values", b"scan_acquisition_time")


#: Suffixes an ANDI/MS export commonly uses. The same content may arrive as
#: ``.cdf`` or, after a rename, as ``.nc``; both must reach the rejection.
ANDI_SUFFIXES = (".cdf", ".nc")


def _detect(head: bytes, suffix: str) -> bool:
    """Claim classic NetCDF by its magic and NetCDF-4 by HDF5 plus the suffix.

    NetCDF-4 has no magic of its own: the file *is* an HDF5 document. The
    extension is what separates it from a MAT v7.3 file or a plain HDF5 file.
    Classic files carrying ANDI/MS variable names are left to the dedicated
    rejection, whatever suffix they arrive with.
    """
    lowered = suffix.lower()
    if head.startswith(CDF_MAGIC):
        if lowered in ANDI_SUFFIXES and any(marker in head for marker in ANDI_MS_MARKERS):
            return False
        return True
    if lowered not in EXTENSIONS:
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
