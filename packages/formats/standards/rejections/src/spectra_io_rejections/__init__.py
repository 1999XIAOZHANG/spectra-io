"""Known formats that spectra-io recognises but deliberately does not read.

These are declarations, not readers. They turn an otherwise generic
``UnknownFormatError`` into a ``KnownButRejectedError`` with a reason and an
export path, without adding anything to the ``FormatPlugin`` contract.
"""

from __future__ import annotations

from spectra_io import (
    PRIORITY_EXTENSION_ONLY,
    PRIORITY_FORMAT_MAGIC,
    FormatRejection,
)


def _beyond_ms1(head: bytes, suffix: str) -> bool:
    """True for mzML documents that declare MS2 or higher spectra."""
    if suffix != ".mzml":
        return False
    lowered = head.lower()
    if b"ms level" not in lowered:
        return False
    return b'value="2"' in lowered or b"value='2'" in lowered or b"ms2" in lowered


rejections = (
    FormatRejection(
        name="witec-wip",
        vendor="WiTec",
        extensions=(".wip", ".wid"),
        reason="WiTec native project containers are undocumented and not supported in 1.0.0.",
        suggestion=(
            "Export the project from WiTec to TXT or CSV, then read it with "
            "the spectral-table plugin."
        ),
        priority=PRIORITY_EXTENSION_ONLY,
    ),
    FormatRejection(
        name="andi-ms-netcdf",
        vendor="ASTM ANDI / MS",
        extensions=(".cdf",),
        magic=(b"CDF\x01", b"CDF\x02"),
        reason="ANDI/MS NetCDF mass-spectrometry files are not implemented in 1.0.0.",
        suggestion="Convert the file to mzML with msconvert, then retry with an mzML reader.",
        priority=PRIORITY_FORMAT_MAGIC,
    ),
    FormatRejection(
        name="mzml-beyond-ms1",
        vendor="HUPO PSI",
        detector=_beyond_ms1,
        reason=(
            "MS2 and higher mzML spectra are out of scope for 1.0.0; "
            "the MS1-only reader is planned separately."
        ),
        suggestion="Use msconvert to export the MS1 spectra to CSV.",
        priority=PRIORITY_FORMAT_MAGIC,
    ),
)

__all__ = ["rejections"]
