"""Constants of the generic HDF5 container.

This file is the single source of truth for the structure this plugin relies
on. See docs/formats/standards/hdf5.md for the confidence levels.
"""

from __future__ import annotations

#: Extensions handled by the plugin. HDF5 is a container, so the planner only
#: needs to cover the suffixes vendors actually ship.
EXTENSIONS = (".h5", ".hdf5", ".hdf", ".he5")

#: The HDF5 superblock signature. It is a *container* signature: MAT v7.3 and
#: NetCDF-4 files start with the same bytes. It therefore lives here and in the
#: detector only; it is deliberately not added to the core probe containers.
HDF5_SIGNATURE = b"\x89HDF\r\n\x1a\n"

#: Offsets where the superblock can start: byte 0, or byte 512 when the file
#: has a user block. Only these two offsets are checked, as the HDF5 file
#: specification defines.
SIGNATURE_OFFSETS = (0, 512)

#: The optional extra that installs h5py.
EXTRA = "hdf5"

#: The third party package the extra installs.
DEPENDENCY_PACKAGE = "h5py"

#: Hint appended to MissingExtraError messages.
DEPENDENCY_HINT = "install spectra-io-hdf5[hdf5] (h5py>=3.8)"

#: Dataset names that identify the independent variable.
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
    "energy",
    "opd",
)

#: Attributes that carry a unit.
UNIT_ATTRIBUTES = ("units", "unit", "Units", "UNIT")

#: Attribute values that mark the independent-variable axis.
AXIS_ATTRIBUTES = ("axis", "AXIS", "Axis")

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

#: The largest number of dimensions the generic reader flattens.
MAX_DIMS = 3
