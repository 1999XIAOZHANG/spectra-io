"""FGI XML + HDF5 plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, FormatPlugin

from .constants import EXTENSIONS, MARKERS
from .reader import read_fgi


def _detect(head: bytes, suffix: str) -> bool:
    """Claim a file only when the suffix and both XML markers agree."""
    if suffix.lower() not in EXTENSIONS:
        return False
    return all(marker in head for marker in MARKERS)


plugin = FormatPlugin(
    name="fgi-hdf5-xml",
    vendor="FGI",
    extensions=EXTENSIONS,
    detector=_detect,
    reader=read_fgi,
    description="FGI measurement XML with a sibling HDF5 spectral payload (h5py extra)",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
)

__all__ = ["plugin", "read_fgi"]
