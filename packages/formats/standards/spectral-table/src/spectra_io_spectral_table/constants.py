"""Constants of the axis-first spectral text table format.

Many instruments and conversion tools export a spectrum as a text table where
every row is one spectral point and the first column is the spectral axis. This
reader handles that orientation, for whatever the vendor happens to call it.
"""

from __future__ import annotations

#: File extensions this reader claims.
EXTENSIONS = (".csv", ".tsv", ".txt", ".dat", ".asc", ".spt", ".spu")

#: Header names that mark the first column as the spectral axis.
AXIS_LABELS = (
    "x",
    "x-axis",
    "axis",
    "wavelength",
    "wavelengths",
    "wavelength_nm",
    "wavelength_um",
    "wavelength_cm-1",
    "wavenumber",
    "wavenumbers",
    "wavenumber_cm-1",
    "raman shift",
    "nm",
    "um",
)

#: Metadata keys that name the axis unit.
UNIT_KEYS = (
    "x units",
    "xunits",
    "x unit",
    "wavelength units",
    "wavelength_units",
    "units",
)

#: Metadata keys that declare the first column as the axis.
AXIS_KEYS = ("first column", "x axis", "axis", "x-axis", "x values")

#: Unit -> (axis unit, axis kind).
UNIT_KINDS = {
    "nm": ("nm", "wavelength"),
    "nanometer": ("nm", "wavelength"),
    "um": ("um", "wavelength"),
    "micron": ("um", "wavelength"),
    "cm-1": ("cm-1", "wavenumber"),
    "cm^-1": ("cm-1", "wavenumber"),
    "1/cm": ("cm-1", "wavenumber"),
    "raman shift": ("cm-1", "raman shift"),
}

#: Label fragments that mark a column as a reflectance signal.
REFLECTANCE_LABELS = (("reflect", "refl", "r%"),)

#: Label fragments that mark a column as an absorbance signal.
ABSORBANCE_LABELS = (("absorb", "trans", "t%"),)

#: Label fragments that mark a column as raw detector counts.
COUNTS_LABELS = ("dn", "counts", "raw", "intensity", "signal")
