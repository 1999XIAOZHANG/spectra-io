"""Bruker BES3T / ESP EPR plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_FORMAT_MAGIC, FormatPlugin

from .constants import ESP_PAR_MARKERS, EXTENSIONS, MAGIC_BES3T
from .reader import read_bruker_bes3t


def _looks_like_esp_par(head: bytes) -> bool:
    """True when the head is an ESP/WinEPR parameter file."""
    text = head.decode("latin-1", errors="ignore")
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("*"):
            continue
        key = stripped.split(None, 1)[0].upper()
        return key in ESP_PAR_MARKERS
    return False


def detect_bruker_bes3t(head: bytes, suffix: str) -> bool:
    """Content probe for the descriptor side of either pair.

    A BES3T ``.dsc`` is recognised by its ``#DESC`` section header plus the
    ``IKKF`` key. A ``.par`` is ESP when its first key is one of the documented
    ESP parameters. The probe is content-first, so a descriptor with an unusual
    suffix is still found; data-only siblings are never detected: ``.spc`` is
    shared with GRAMS/Shimadzu and ``.dta`` has no header at all.
    """
    del suffix  # detection is based on content, never on the file name
    if head.startswith(MAGIC_BES3T) and b"IKKF" in head:
        return True
    return _looks_like_esp_par(head)


plugin = FormatPlugin(
    name="bruker-bes3t",
    vendor="Bruker",
    extensions=EXTENSIONS,
    magic=(MAGIC_BES3T,),
    reader=read_bruker_bes3t,
    writer=None,
    description="Bruker BES3T (.DSC/.DTA) and legacy ESP (.par/.spc) EPR pairs",
    priority=PRIORITY_FORMAT_MAGIC,
    experimental=True,
    detector=detect_bruker_bes3t,
)

__all__ = ["detect_bruker_bes3t", "plugin", "read_bruker_bes3t"]
