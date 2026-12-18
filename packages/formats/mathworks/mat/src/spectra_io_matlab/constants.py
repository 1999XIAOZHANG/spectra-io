"""Constants for MATLAB MAT v5/v7 and RData files."""

from __future__ import annotations

#: Extensions handled by the combined MATLAB/RData plugin.
EXTENSIONS = (".mat", ".MAT", ".rdata", ".RData", ".rda")

#: MATLAB v5/v7 header text, at offset 0.
MAT_SIGNATURE = b"MATLAB 5.0 MAT-file"

#: HDF5 signature used by MAT v7.3. It is a container signature, not a format
#: magic: the plugin claims a v7.3 file through its detector, which also needs
#: the ``.mat`` extension.
HDF5_SIGNATURE = b"\x89HDF\r\n\x1a\n"

#: Offsets where the HDF5 superblock can start (byte 0 or a 512 byte user block).
HDF5_SIGNATURE_OFFSETS = (0, 512)

#: Version reported in metadata for a v7.3 file.
MAT73_VERSION = 7.3

#: The optional extra that installs h5py for MAT v7.3.
HDF5_EXTRA = "hdf5"

#: The third party package the extra installs.
HDF5_DEPENDENCY_PACKAGE = "h5py"

#: Hint appended to MissingExtraError messages.
HDF5_DEPENDENCY_HINT = "install spectra-io-matlab[hdf5] (h5py>=3.8)"

#: ``MATLAB_class`` values that carry numeric arrays in a v7.3 file.
MAT73_NUMERIC_CLASSES = (
    "double",
    "single",
    "int8",
    "uint8",
    "int16",
    "uint16",
    "int32",
    "uint32",
    "int64",
    "uint64",
)

#: RData serialization headers (after optional gzip decompression).
RDATA_SIGNATURES = (b"RDX2\n", b"RDX3\n")

#: gzip magic, used only as a hint for RData detection.
GZIP_SIGNATURE = b"\x1f\x8b"

#: MAT data element types.
MI_INT8 = 1
MI_UINT8 = 2
MI_INT16 = 3
MI_UINT16 = 4
MI_INT32 = 5
MI_UINT32 = 6
MI_SINGLE = 7
MI_DOUBLE = 9
MI_INT64 = 12
MI_UINT64 = 13
MI_MATRIX = 14
MI_COMPRESSED = 15

#: MAT numeric classes and their byte widths.
NUMERIC_CLASSES = {
    6: ("f8", 8),
    7: ("f4", 4),
    8: ("i1", 1),
    9: ("u1", 1),
    10: ("i2", 2),
    11: ("u2", 2),
    12: ("i4", 4),
    13: ("u4", 4),
    14: ("i8", 8),
    15: ("u8", 8),
}

#: Axis variable names used when selecting a spectral axis.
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
)

#: R serialization SEXP type codes.
R_NILVALUE = 254
R_REFSXP = 255
R_SYMSXP = 1
R_LISTSXP = 2
R_CHARSXP = 9
R_LGLSXP = 10
R_INTSXP = 13
R_REALSXP = 14
R_CPLXSXP = 15
R_STRSXP = 16
R_VECSXP = 19
R_EXPRSXP = 20
R_RAWSXP = 24

R_HAS_ATTR = 1 << 9
R_HAS_TAG = 1 << 10
