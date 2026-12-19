"""Constants of the Thermo Fisher OMNIC format.

OMNIC files are a fixed prologue followed by a directory of 16 byte key/value
entries. Each entry points at a block somewhere else in the file.
"""

from __future__ import annotations

#: The two file signatures OMNIC uses.
SIGNATURE_SPA = b"Spectral Data File\r\n"
SIGNATURE_SRS = b"Spectral Exte File\r\n"

#: ``.srsx`` is the newer spelling of the series container. No distinct
#: signature has been observed, so it is accepted with the ``.srs`` signature
#: and the series layout below. The navigation arrays it adds are not decoded.
SIGNATURE_SRSX = SIGNATURE_SRS

#: Localised container names written to metadata.
CONTAINER_SPA = "spa"
CONTAINER_SPG = "spg"
CONTAINER_SERIES = "series"

#: Suffixes that declare each container. Content decides the container; the
#: suffix is only compared against it so a mismatch is reported, never repaired.
CONTAINER_SUFFIXES = {
    CONTAINER_SPA: (".spa",),
    CONTAINER_SPG: (".spg",),
    CONTAINER_SERIES: (".srs", ".srsx"),
}

#: Series suffixes. ``.srsx`` keeps the ``.srs`` payload plus navigation arrays
#: (``ORGN``/``WMAP``) that this reader does not decode.
SERIES_EXTENSIONS = (".srs", ".srsx")

#: Offset of the original file name.
NAME_OFFSET = 30

#: Maximum length of the original file name.
NAME_LENGTH = 256

#: Offset of the number of key table entries.
KEY_COUNT_OFFSET = 294

#: Offset of the acquisition timestamp (seconds since 1899-12-31).
TIMESTAMP_OFFSET = 296

#: Offset of the key/value directory.
DIRECTORY_OFFSET = 304

#: Size of one directory entry.
DIRECTORY_ENTRY_SIZE = 16

#: Directory keys.
KEY_HEADER = 2
KEY_INTENSITIES = 3
KEY_USER_TEXT = 4
KEY_HISTORY = 27
KEY_SPECTRUM_TITLE = 107
KEY_SAMPLE_INTERFEROGRAM = 102
KEY_BACKGROUND_INTERFEROGRAM = 103
KEY_END = 0

#: Offsets inside a spectral header block.
HEADER_NX = 4
HEADER_X_UNITS = 8
HEADER_DATA_UNITS = 12
HEADER_FIRST_X = 16
HEADER_LAST_X = 20
HEADER_SCAN_POINTS = 28
HEADER_ZPD = 32
HEADER_NSCAN = 36
HEADER_NBGSCAN = 52
HEADER_COLLECTION_LENGTH = 68
HEADER_REFERENCE_FREQUENCY = 80
HEADER_OPTICAL_VELOCITY = 188
HEADER_HISTORY = 208

#: Offsets of the series specific fields (only used by .srs).
SERIES_NAME = 938
SERIES_NAME_LENGTH = 256
SERIES_COLLECTION_LENGTH = 1002
SERIES_LAST_Y = 1006
SERIES_FIRST_Y = 1010
SERIES_NY = 1026
SERIES_HISTORY = 1200

#: The .srs format is located by scanning for this byte pattern.
SERIES_ANCHOR = bytes.fromhex("02000000180000000000")

#: Distances between an anchor and the block it points at (negative: the
#: block sits before the anchor).
ANCHOR_TO_HEADER = -152
ANCHOR_TO_DATA = -60

#: Size of the per spectrum tag that precedes the samples.
SPECTRUM_TAG_SIZE = 84

#: Bytes skipped between two records of a series.
SPECTRUM_GAP = 16

#: X axis unit codes.
X_UNITS = {
    1: ("cm-1", "wavenumber"),
    2: (None, "data point"),
    3: ("nm", "wavelength"),
    4: ("um", "wavelength"),
    32: ("cm-1", "raman shift"),
}

#: Data (Y) unit codes.
DATA_UNITS = {
    11: ("percent", "reflectance"),
    12: (None, "log(1/R)"),
    15: (None, "single beam"),
    16: ("percent", "transmittance"),
    17: (None, "absorbance"),
    20: (None, "Kubelka-Munk"),
    21: (None, "reflectance"),
    22: ("V", "detector signal"),
    26: (None, "photoacoustic"),
    31: (None, "Raman intensity"),
}
