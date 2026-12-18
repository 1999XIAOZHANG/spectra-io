"""Constants of the NetCDF classic and NetCDF-4 formats.

This file is the single source of truth for the byte layout. NetCDF classic
(CDF-1, CDF-2 and CDF-5) is parsed with the standard library only; NetCDF-4 is
an HDF5 file and is routed to h5py.
"""

from __future__ import annotations

#: Extensions handled by the plugin.
EXTENSIONS = (".nc", ".nc4", ".cdf", ".netcdf")

#: Classic NetCDF magic: "CDF" plus the version byte.
#: 1 = classic, 2 = 64-bit offset, 5 = 64-bit data (CDF-5).
CDF_MAGIC = (b"CDF\x01", b"CDF\x02", b"CDF\x05")

#: Version byte to human readable name.
VERSION_NAMES = {1: "classic", 2: "64-bit offset", 5: "64-bit data"}

#: The HDF5 superblock signature used by NetCDF-4. It is a container
#: signature, so it is only used by the detector and never by a magic entry.
HDF5_SIGNATURE = b"\x89HDF\r\n\x1a\n"

#: Offsets where the HDF5 superblock can start (offset 0 or a 512 byte user
#: block).
HDF5_SIGNATURE_OFFSETS = (0, 512)

#: Header tags of the classic format.
NC_DIMENSION = 0x0A
NC_VARIABLE = 0x0B
NC_ATTRIBUTE = 0x0C

#: numrecs value that marks a file written by a streaming writer. The real
#: record count then has to be derived from the file size.
STREAMING = 0xFFFFFFFF

#: The dimension size that marks the unlimited dimension.
NC_UNLIMITED = 0

#: Type codes and their (numpy dtype, byte width). NetCDF data is big-endian.
NC_BYTE = 1
NC_CHAR = 2
NC_SHORT = 3
NC_INT = 4
NC_FLOAT = 5
NC_DOUBLE = 6
NC_UBYTE = 7
NC_USHORT = 8
NC_UINT = 9
NC_INT64 = 10
NC_UINT64 = 11

TYPE_INFO = {
    NC_BYTE: ("i1", 1),
    NC_CHAR: ("S1", 1),
    NC_SHORT: (">i2", 2),
    NC_INT: (">i4", 4),
    NC_FLOAT: (">f4", 4),
    NC_DOUBLE: (">f8", 8),
    NC_UBYTE: ("u1", 1),
    NC_USHORT: (">u2", 2),
    NC_UINT: (">u4", 4),
    NC_INT64: (">i8", 8),
    NC_UINT64: (">u8", 8),
}

#: Attribute names that carry a unit.
UNIT_ATTRIBUTES = ("units", "unit", "Units", "UNIT")

#: Attribute names that mark missing values.
FILL_ATTRIBUTES = ("_FillValue", "missing_value")

#: The optional extra that installs h5py for NetCDF-4.
EXTRA = "nc4"

#: The third party package the extra installs.
DEPENDENCY_PACKAGE = "h5py"

#: Hint appended to MissingExtraError messages.
DEPENDENCY_HINT = "install spectra-io-netcdf[nc4] (h5py>=3.8)"

#: Variable names that identify the independent variable.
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

#: NetCDF-4 marks a dimension dataset with this ``CLASS`` attribute.
NC4_DIMENSION_CLASS = b"DIMENSION_SCALE"
