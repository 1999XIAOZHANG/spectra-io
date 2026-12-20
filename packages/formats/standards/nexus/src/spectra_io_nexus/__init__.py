"""NeXus NXentry/NXdata plugin for spectra-io."""

from __future__ import annotations

from pathlib import Path

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import (
    DETECTOR_MARKERS,
    EXTENSIONS,
    HDF5_SIGNATURE,
    SIGNATURE_OFFSETS,
)
from .reader import read_nexus


def has_hdf5_signature(head: bytes) -> bool:
    """True when the HDF5 superblock sits at offset 0 or 512."""
    for offset in SIGNATURE_OFFSETS:
        if head[offset : offset + len(HDF5_SIGNATURE)] == HDF5_SIGNATURE:
            return True
    return False


def _h5py_available() -> bool:
    """False when the optional h5py extra is missing; never raises."""
    try:
        import h5py  # noqa: F401
    except ImportError:
        return False
    return True


def _detect(head: bytes, suffix: str) -> bool:
    """Claim an HDF5 file whose first 4 KiB carries NeXus class markers.

    The detector contract only receives the file head, so it cannot open the
    HDF5 tree; the reader performs the authoritative NX_class walk. Reaching a
    ``.h5``/``.hdf5`` file through this pre-filter is what lets NeXus win over
    the generic HDF5 container by priority. A ``.nxs`` file is selected by its
    extension even when the markers sit past the head.

    Without h5py the plugin must not claim a file it cannot verify, so the
    detector returns False; the reader still raises MissingExtraError when the
    plugin is selected explicitly or by the ``.nxs`` extension.
    """
    if suffix.lower() not in EXTENSIONS:
        return False
    if not has_hdf5_signature(head):
        return False
    if not _h5py_available():
        return False
    return all(marker in head for marker in DETECTOR_MARKERS)


def read_nexus_lazy(path: Path | str):
    """Read through the memory-mapped signal path, with stated fallbacks."""
    return read_nexus(path, lazy=True)


plugin = FormatPlugin(
    name="nexus",
    vendor="NeXus",
    extensions=EXTENSIONS,
    detector=_detect,
    reader=read_nexus,
    lazy_reader=read_nexus_lazy,
    description="NeXus NXentry/NXdata datasets (h5py extra)",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["has_hdf5_signature", "plugin", "read_nexus", "read_nexus_lazy"]
