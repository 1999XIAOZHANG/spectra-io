"""Bruker TopSpin ``.d/`` NMR plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, DirectoryFacts, FormatPlugin

from .constants import ACQUISITION_PARAMS, DIRECTORY_ENTRIES, EXTENSIONS, FID_FILE, SER_FILE
from .reader import read_bruker_topspin


def detect_topspin_directory(facts: DirectoryFacts) -> bool:
    """Claim a directory only when it is a real TopSpin ``.d`` layout."""
    if not facts.has(ACQUISITION_PARAMS):
        return False
    if not (facts.has(FID_FILE) or facts.has(SER_FILE)):
        return False
    try:
        head = (facts.path / ACQUISITION_PARAMS).read_bytes()[:4096]
    except OSError:
        return False
    return head.lstrip().startswith(b"##")


plugin = FormatPlugin(
    name="bruker-topspin",
    vendor="Bruker",
    extensions=EXTENSIONS,
    reader=read_bruker_topspin,
    writer=None,
    description="Bruker TopSpin NMR datasets (.d directory: acqus, fid, pdata)",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
    supports_directories=True,
    supports_files=False,
    directory_entries=DIRECTORY_ENTRIES,
    directory_detector=detect_topspin_directory,
)

__all__ = ["detect_topspin_directory", "plugin", "read_bruker_topspin"]
