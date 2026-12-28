"""Excel XLSX plugin for spectra-io."""

from __future__ import annotations

from spectra_io import PRIORITY_GENERIC_DETECTOR, FormatPlugin

from .constants import EXTENSIONS, WORKBOOK_PARTS, ZIP_SIGNATURE
from .reader import read_excel


def _detect(head: bytes, suffix: str) -> bool:
    """Claim an OOXML workbook by ZIP signature plus workbook parts."""
    if suffix.lower() not in EXTENSIONS:
        return False
    if not head.startswith(ZIP_SIGNATURE):
        return False
    return all(part in head for part in WORKBOOK_PARTS)


plugin = FormatPlugin(
    name="excel",
    vendor="Microsoft",
    extensions=EXTENSIONS,
    detector=_detect,
    reader=read_excel,
    description="Excel XLSX worksheets with an x column and numeric spectra",
    priority=PRIORITY_GENERIC_DETECTOR,
    experimental=True,
)

__all__ = ["plugin", "read_excel"]
