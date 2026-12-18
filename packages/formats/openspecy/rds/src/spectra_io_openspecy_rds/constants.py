"""Constants of the OpenSpecy ``.rds`` container.

This file is the single source of truth for the byte layout this reader relies
on. Two layers are described:

* the ``saveRDS()`` container: an optional compression wrapper, the ``X\\n``
  serialization header, the three-integer version block and the XDR SEXP
  stream (R Internals, "Serialization Formats");
* the OpenSpecy object: a three element list ``wavenumber`` / ``spectra`` /
  ``metadata`` with class ``"OpenSpecy"`` (OpenSpecy package documentation).

The SEXP type codes and flag masks below come from R's public serialization
format description. No R or OpenSpecy implementation code is copied; only the
wire format facts are recorded here.
"""

from __future__ import annotations

#: File extensions handled by this plugin.
EXTENSIONS = (".rds", ".RDS")

#: Compression wrappers ``saveRDS()`` can apply (``compress=`` argument).
GZIP_SIGNATURE = b"\x1f\x8b"
BZIP2_SIGNATURE = b"BZh"
XZ_SIGNATURE = b"\xfd7zXZ\x00"

#: Value reported in metadata when the stream is not compressed.
COMPRESSION_NONE = "none"

#: ``X\\n`` is XDR (big endian), ``B\\n`` is native binary, ``A\\n`` is ASCII.
SERIALIZATION_HEADERS = {b"X\n": ">", b"B\n": "<"}
ASCII_SERIALIZATION_HEADER = b"A\n"

#: Serialization format versions this reader understands. Version 3 adds the
#: reference table for symbols and ALTREP support; version 2 is still written
#: by older R releases.
SERIALIZATION_VERSIONS = (2, 3)

#: Version 3 stores the writer's native encoding as a length prefixed name
#: right after the version block. R refuses names longer than R_CODESET_MAX.
MAX_ENCODING_NAME_BYTES = 1000

#: Bytes of the serialization header plus the version block that the detector
#: needs in order to decide whether a compressed stream is an RDS file.
DETECTION_HEAD_BYTES = 32

#: Mask that extracts the SEXPTYPE from a serialized flags integer.
TYPE_MASK = 0xFF

#: Flag bits of a serialized SEXP (R Internals, ``PackFlags``).
FLAG_OBJECT = 1 << 8
FLAG_HAS_ATTR = 1 << 9
FLAG_HAS_TAG = 1 << 10
FLAG_LEVELS_SHIFT = 12

#: SEXPTYPE values that appear in an RDS stream.
R_NILSXP = 0
R_SYMSXP = 1
R_LISTSXP = 2
R_CLOSXP = 3
R_ENVSXP = 4
R_PROMSPX = 5
R_LANGSXP = 6
R_SPECIALSXP = 7
R_BUILTINSXP = 8
R_CHARSXP = 9
R_LGLSXP = 10
R_INTSXP = 13
R_REALSXP = 14
R_CPLXSXP = 15
R_STRSXP = 16
R_DOTSXP = 17
R_VECSXP = 19
R_EXPRSXP = 20
R_EXTPTRSXP = 22
R_WEAKREFSXP = 23
R_RAWSXP = 24
R_S4SXP = 25

#: Sentinels that replace a SEXP in the stream. ``REFSXP`` is special: the
#: reference index is packed into the upper 24 bits of the flags integer and
#: only written separately when those bits are zero.
R_REFSXP = 255
R_NILVALUE_SXP = 254
R_GLOBALENV_SXP = 253
R_UNBOUNDVALUE_SXP = 252
R_MISSINGARG_SXP = 251
R_BASENAMESPACE_SXP = 250
R_NAMESPACESXP = 249
R_PACKAGESXP = 248
R_PERSISTSXP = 247
R_EMPTYENV_SXP = 242
R_BASEENV_SXP = 241
R_ALTREP_SXP = 238

#: Special values that terminate a stream without carrying a payload.
R_PLACEHOLDER_TYPES = frozenset(
    {
        R_GLOBALENV_SXP,
        R_UNBOUNDVALUE_SXP,
        R_MISSINGARG_SXP,
        R_BASENAMESPACE_SXP,
        R_EMPTYENV_SXP,
        R_BASEENV_SXP,
    }
)

#: Pairlist-like types share one iterative wire layout: optional attributes,
#: optional tag, then the car, repeated until a non-pairlist flags integer.
R_PAIRLIST_TYPES = frozenset({R_LISTSXP, R_CLOSXP, R_PROMSPX, R_LANGSXP, R_DOTSXP})

#: CHARSXP encoding levels (bits 12-13 of the flags integer).
CHARSXP_ENCODINGS = {0: "native", 1: "utf-8", 2: "latin-1", 3: "bytes"}

#: NA sentinels. ``NA_REAL`` is a NaN with this payload; ``NA_INTEGER`` is the
#: smallest int32 and is also used for logical NA.
NA_INTEGER = -(2**31)
NA_REAL_PAYLOAD = 1954

#: ALTREP classes this reader expands. The serialized state of both is a REAL
#: vector of three values: length, first value, increment.
ALTREP_COMPACT_INTSEQ = "compact_intseq"
ALTREP_COMPACT_REALSEQ = "compact_realseq"
ALTREP_COMPACT_CLASSES = frozenset({ALTREP_COMPACT_INTSEQ, ALTREP_COMPACT_REALSEQ})
ALTREP_STATE_VALUES = 3

#: Guard rails against corrupt or hostile streams. A real spectral library is
#: far smaller than these limits.
MAX_ELEMENTS = 50_000_000
MAX_STRING_BYTES = 64 * 1024 * 1024
MAX_DEPTH = 64

#: Names OpenSpecy uses for the three components of an OpenSpecy object.
OPENSPECY_CLASS = "openspecy"
OPENSPECY_WAVENUMBER_KEYS = ("wavenumber", "wavenumbers", "wave_number")
OPENSPECY_SPECTRA_KEYS = ("spectra", "spectrum", "intensities")
OPENSPECY_METADATA_KEYS = ("metadata", "meta")

#: Column names accepted as the independent variable in a data frame or list.
AXIS_NAMES = (
    "wavenumber",
    "wavenumbers",
    "wave_number",
    "wavelength",
    "wavelengths",
    "raman_shift",
    "raman shift",
    "shift",
    "lambda",
    "wn",
    "x",
    "axis",
)

#: Unit and label attached to the wavenumber axis.
AXIS_UNIT = "cm-1"
AXIS_LABEL = "wavenumber"

#: Producer recorded in the dataset provenance.
PRODUCER = "R / OpenSpecy"

#: Prefix of every metadata key this plugin writes.
METADATA_PREFIX = "openspecy"
RDS_PREFIX = "rds"

#: Fallback names for spectra that carry no column names.
SERIES_NAME_PREFIX = "spectrum"
