"""Agilent/Varian NMR ``fid`` + ``procpar`` plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_VENDOR_DETECTOR, DirectoryFacts, FormatPlugin

from .constants import DIRECTORY_ENTRIES, EXTENSIONS, PROCPAR_MARKERS
from .reader import read_agilent_varian_nmr


def detect_varian_directory(facts: DirectoryFacts) -> bool:
    """Claim a directory only when it is a real ``fid`` + ``procpar`` layout."""
    if not facts.has(*DIRECTORY_ENTRIES):
        return False
    try:
        text = (facts.path / "procpar").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        return line.split()[0].lower() in PROCPAR_MARKERS
    return False


plugin = FormatPlugin(
    name="agilent-varian-nmr",
    vendor="Agilent/Varian",
    extensions=EXTENSIONS,
    reader=read_agilent_varian_nmr,
    writer=None,
    description="Agilent/Varian VNMR NMR datasets (.fid directory: fid, procpar)",
    priority=PRIORITY_VENDOR_DETECTOR,
    experimental=True,
    supports_directories=True,
    supports_files=False,
    directory_entries=DIRECTORY_ENTRIES,
    directory_detector=detect_varian_directory,
)

__all__ = ["detect_varian_directory", "plugin", "read_agilent_varian_nmr"]
