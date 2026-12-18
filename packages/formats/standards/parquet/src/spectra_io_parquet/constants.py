"""Constants of the Parquet tabular container."""

from __future__ import annotations

#: Extensions handled by the plugin.
EXTENSIONS = (".parquet", ".pq")

#: Parquet files start and end with this four byte magic.
PARQUET_MAGIC = b"PAR1"

#: The optional extra that installs pyarrow.
EXTRA = "parquet"

#: The third party package the extra installs.
DEPENDENCY_PACKAGE = "pyarrow"

#: Hint appended to MissingExtraError messages.
DEPENDENCY_HINT = "install spectra-io-parquet[parquet] (pyarrow>=14)"

#: Column names that identify the independent variable.
AXIS_NAMES = (
    "wavelength",
    "wavelengths",
    "wavenumber",
    "wavenumbers",
    "x",
    "axis",
    "lambda",
    "wn",
    "nm",
    "cm-1",
    "shift",
    "raman_shift",
)

#: Unit fragments mapped onto the canonical unit string of the data model.
AXIS_UNIT_HINTS = {
    "nanometer": "nm",
    "nm": "nm",
    "wavenumber": "cm-1",
    "cm-1": "cm-1",
    "cm^-1": "cm-1",
    "cm⁻¹": "cm-1",
    "1/cm": "cm-1",
}

#: Schema metadata keys that may hold the axis unit.
UNIT_METADATA_KEYS = ("units", "unit", "axis_units", "wavelength_units", "spectra_io.axis_unit")
