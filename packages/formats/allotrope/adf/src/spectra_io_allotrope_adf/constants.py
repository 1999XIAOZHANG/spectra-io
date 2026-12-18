"""Constants of the Allotrope Data Format (ADF) container.

ADF is an HDF5 document with four fixed top-level groups and data cubes stored
under ``/data-cubes``. See docs/formats/allotrope/adf.md for confidence levels.
"""

from __future__ import annotations

#: ADF files use the .adf suffix and the HDF5 superblock.
EXTENSIONS = (".adf",)
HDF5_SIGNATURE = b"\x89HDF\r\n\x1a\n"
SIGNATURE_OFFSETS = (0, 512)

#: Every ADF document declares these four top-level groups.
REQUIRED_GROUPS = ("data-cubes", "data-description", "data-package", "named-graphs")

#: Data-cube layout.
CUBES_GROUP = "data-cubes"
MEASURES_GROUP = "measures"
SCALES_GROUP = "scales"

#: The optional extra that installs h5py.
EXTRA = "hdf5"
DEPENDENCY_PACKAGE = "h5py"
DEPENDENCY_HINT = "install spectra-io-allotrope-adf[hdf5] (h5py>=3.8)"

#: Attributes that carry a unit.
UNIT_ATTRIBUTES = ("unit", "units", "Unit", "Units")

#: Attributes that carry a human-readable label.
LABEL_ATTRIBUTES = ("title", "label", "name", "description", "long_name")

#: Scale-name fragments that identify the independent variable.
AXIS_NAMES = (
    "wavelength",
    "wavenumber",
    "time",
    "retention",
    "mass",
    "mz",
    "shift",
    "energy",
    "index",
    "scale",
    "x",
)

#: Unit fragments mapped onto the canonical unit string of the data model.
AXIS_UNIT_HINTS = {
    "nanometer": "nm",
    "nanometers": "nm",
    "nm": "nm",
    "wavenumber": "cm-1",
    "cm-1": "cm-1",
    "cm^-1": "cm-1",
    "cm⁻¹": "cm-1",
    "1/cm": "cm-1",
    "second": "s",
    "seconds": "s",
    "s": "s",
}

#: The largest number of dimensions the reader keeps before flattening.
MAX_DIMS = 3
