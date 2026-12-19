"""Constants of the Thermo Fisher GRAMS / Galactic SPC format.

The SPC container was designed by Galactic Industries in the 1990s and is still
written by GRAMS/AI, LabSpec, WiRE and others. The facts below come from the
published format description (Galactic UDF 1997) and from reading open source
implementations; see docs/formats/thermo/grams.md.
"""

from __future__ import annotations

#: Size of the new-format file header, in bytes.
HEADER_SIZE = 512

#: Size of the old-format header (which embeds the first sub-header), in bytes.
OLD_HEADER_SIZE = 256

#: Offset of the first sub-header inside an old-format file.
OLD_FIRST_SUBHEADER_OFFSET = 224

#: Size of one sub-header, in bytes.
SUBHEADER_SIZE = 32

#: Size of one sub-file directory entry, in bytes.
DIRECTORY_ENTRY_SIZE = 12

#: Size of the log block header, in bytes.
LOG_HEADER_SIZE = 64

#: Version byte values.
VERSION_NEW_LITTLE_ENDIAN = 0x4B
VERSION_NEW_BIG_ENDIAN = 0x4C
VERSION_OLD = 0x4D

#: ZIP container signatures. The SPC version byte sits at offset 1, so a ZIP
#: local header (``PK\x03\x04``, byte 1 = ``K`` = 0x4B) would otherwise match the
#: little-endian version byte and let every ZIP archive claim this format.
ZIP_SIGNATURES = (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")

#: Upper bound of the ``fnpts`` field used by the content detector.
MAX_POINTS = 16_777_216

#: File flag bits (byte 0 of the header).
TSPREC = 0x01  # 16 bit fixed point Y values
TCGRAM = 0x02  # chromatogram
TMULTI = 0x04  # multiple sub-files
TRANDM = 0x08  # random Z values
TORDRD = 0x10  # ordered but irregular Z values
TALABS = 0x20  # custom axis labels in fcatxt
TXYXYS = 0x40  # every sub-file carries its own X array
TXVALS = 0x80  # explicit X array

#: Sub-file flag bits (byte 0 of the sub-header).
SUBCHGD = 0x01
SUBNOPT = 0x08
SUBMODF = 0x80

#: The exponent value that marks IEEE float32 Y values.
FEXP_IEEE = -128

#: X unit codes (fxtype / fztype / fwtype share this table).
X_UNITS = {
    0: "arbitrary",
    1: "cm-1",
    2: "um",
    3: "nm",
    4: "s",
    5: "min",
    6: "Hz",
    7: "kHz",
    8: "MHz",
    9: "m/z",
    10: "ppm",
    11: "d",
    12: "a",
    13: "cm-1",
    14: "eV",
    16: "diode",
    17: "channel",
    22: "points",
    23: "ms",
    24: "us",
    25: "ns",
    26: "GHz",
    27: "cm",
    28: "m",
    29: "mm",
    30: "h",
}

#: Y unit codes.
Y_UNITS = {
    0: "arbitrary",
    1: "intensity",
    2: "absorbance",
    3: "kubelka-munk",
    4: "counts",
    5: "V",
    6: "degrees",
    7: "mA",
    8: "m",
    9: "mV",
    10: "log(1/R)",
    11: "%",
    12: "intensity",
    13: "relative intensity",
    14: "energy",
    16: "decibel",
    20: "degrees C",
    21: "degrees K",
    22: "index",
    23: "extinction",
    24: "real",
    25: "imaginary",
    26: "complex",
    128: "transmittance",
    129: "reflectance",
    130: "valley",
    131: "emission",
}

#: Experiment type codes (fexper).
EXPERIMENTS = {
    0: "general",
    1: "gas chromatography",
    2: "general chromatography",
    3: "HPLC",
    4: "FT-IR / NIR / FT-Raman",
    5: "NIR",
    6: "UV-VIS",
    7: "UV-VIS",
    8: "X-ray",
    9: "mass spectrometry",
    10: "NMR",
    11: "Raman",
    12: "fluorescence",
    13: "atomic",
    14: "diode array",
}

#: Posting disposition codes (fpost).
POSTING = {
    0: "default",
    1: "saved",
    2: "appended",
    3: "merged",
    4: "background",
    5: "none",
    6: "keep",
    7: "both",
    8: "ask",
}


def effective_exponent(subexp: int, fexp: int, flags: int) -> int:
    """The exponent that decides how the Y values are encoded.

    For multi-file spectra the sub-header wins, except when the file header says
    IEEE float and the sub-header disagrees: in that case the file is read as
    float, which is what the established readers do.
    """
    exponent = subexp if flags & TMULTI else fexp
    if flags & TMULTI and fexp == FEXP_IEEE and subexp != FEXP_IEEE:
        exponent = FEXP_IEEE
    return exponent


def bytes_per_value(exponent: int, flags: int) -> int:
    """How many bytes one Y value occupies."""
    if exponent == FEXP_IEEE:
        return 4
    return 2 if flags & TSPREC else 4


def decode_date(value: int) -> str | None:
    """Decode the packed date field of the new format header."""
    if value == 0:
        return None
    minute = value & 0x3F
    hour = (value >> 6) & 0x1F
    day = (value >> 11) & 0x1F
    month = (value >> 16) & 0x0F
    year = (value >> 20) & 0x0FFF
    if not 1 <= month <= 12:
        return None
    return f"{year:04d}-{month:02d}-{day:02d}T{hour:02d}:{minute:02d}"
