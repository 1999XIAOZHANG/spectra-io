"""Constants of the FGI XML + HDF5 pair.

The XML file is the entry point: it carries measurement metadata and points at
a sibling HDF5 payload. See docs/formats/fgi/hdf5-xml.md for confidence levels.
"""

from __future__ import annotations

#: The XML sidecar is the only extension that is sniffed.
EXTENSIONS = (".xml",)

#: Root element and the element that references the HDF5 payload.
ROOT_TAG = "FGIMeasurement"
REFERENCE_TAG = "DataReference"
REFERENCE_ATTRIBUTE = "path"
METADATA_TAG = "Metadata"

#: Both markers must be present in the first bytes for detection.
MARKERS = (b"<FGIMeasurement", b"<DataReference")

#: The optional extra that installs h5py.
EXTRA = "hdf5"
DEPENDENCY_PACKAGE = "h5py"
DEPENDENCY_HINT = "install spectra-io-fgi-hdf5-xml[hdf5] (h5py>=3.8)"

#: Dataset-name fragments that identify the independent variable.
AXIS_NAMES = (
    "wavelengths",
    "wavelength",
    "wavenumbers",
    "wavenumber",
    "raman_shift",
    "axis",
    "lambda",
    "energy",
    "nm",
    "cm-1",
    "x",
)

#: Dataset-name fragments preferred as the measurement block.
MEASURE_NAMES = ("spectra", "spectrum", "values", "data", "intensity", "measure")

#: Attributes that carry a unit.
UNIT_ATTRIBUTES = ("units", "unit", "Units", "UNIT")

#: Attribute values that mark the independent-variable axis.
AXIS_ATTRIBUTES = ("axis", "AXIS", "Axis")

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
}

#: The largest number of dimensions the mapper keeps before flattening.
MAX_DIMS = 3
