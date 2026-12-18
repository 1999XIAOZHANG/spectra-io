"""Constants for Excel XLSX files."""

from __future__ import annotations

#: Extensions handled by the plugin.
EXTENSIONS = (".xlsx", ".xlsm")

#: XLSX is a ZIP container. This signature is only used by the detector; it is
#: deliberately not exposed as a format magic.
ZIP_SIGNATURE = b"PK\x03\x04"

#: Parts that must be present for a ZIP to be treated as an Excel workbook.
WORKBOOK_PARTS = (b"[Content_Types].xml", b"xl/workbook.xml")

#: Header names that identify the independent-variable column.
AXIS_HEADERS = (
    "wavelength",
    "wavelengths",
    "wavenumber",
    "wavenumbers",
    "x",
    "axis",
    "lambda",
    "nm",
    "cm-1",
)

#: Optional dependency hint.
DEPENDENCY_HINT = "install spectra-io-excel[xlsx] (openpyxl>=3.1)"
