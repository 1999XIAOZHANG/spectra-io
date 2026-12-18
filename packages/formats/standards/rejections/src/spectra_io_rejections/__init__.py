"""Known formats that spectra-io recognises but deliberately does not read.

These are declarations, not readers. They turn an otherwise generic
``UnknownFormatError`` into a ``KnownButRejectedError`` with a reason and an
export path, without adding anything to the ``FormatPlugin`` contract.
"""

from __future__ import annotations

import re

from spectra_io import (
    PRIORITY_EXTENSION_ONLY,
    PRIORITY_FORMAT_MAGIC,
    FormatRejection,
)


def _ms_levels(head: bytes) -> set[int]:
    """MS levels visible in the first bytes of an mzML document."""
    levels: set[int] = set()
    for tag in re.findall(rb"<cvParam\b[^>]*>", head, flags=re.IGNORECASE):
        lowered = tag.lower()
        if b"ms:1000511" not in lowered and b'name="ms level"' not in lowered:
            continue
        value = re.search(rb'value="([^"]+)"', tag)
        if value is not None:
            try:
                levels.add(int(float(value.group(1))))
            except ValueError:
                pass
    return levels


def _beyond_ms1(head: bytes, suffix: str) -> bool:
    """True for mzML documents whose visible spectra are all MS2 or higher."""
    if suffix != ".mzml":
        return False
    levels = _ms_levels(head)
    return bool(levels) and min(levels) > 1


def _andi_ms(head: bytes, suffix: str) -> bool:
    """True when a classic NetCDF header carries ANDI/MS variable names."""
    if suffix and suffix.lower() not in (".cdf", ".nc"):
        return False
    return any(
        marker in head for marker in (b"mass_values", b"intensity_values", b"scan_acquisition_time")
    )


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
        detector=_andi_ms,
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
