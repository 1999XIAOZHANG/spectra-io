"""Constants and provenance of the JEOL Delta ``.jdf`` format.

This module is the single source of truth for the byte layout. It records only
facts: offsets, field sizes, enumerations, parameter names and units. The three
references are MIT and were read on 2026-12-19 under track A (borrow facts and
algorithms, keep attribution); no source text, function structure or identifier
was copied into this project.

The layout was checked against four real files from the MIT
``jeol-data-test`` package, kept locally and never committed: a 1H and a 13C
time-domain FID, one processed 1H spectrum and one 2D HSQC. Every accepted path
is additionally covered by the synthetic fixtures in ``tools/fixtures-gen``.
See ``docs/formats/jeol/jdf.md`` for the full table and confidence notes.
"""

from __future__ import annotations

#: Suffix claimed by the plugin.
EXTENSIONS = (".jdf",)

#: ASCII identifier at offset 0. Eight bytes, no NUL.
FILE_IDENTIFIER = b"JEOL.NMR"
MAGIC = (FILE_IDENTIFIER,)

#: The header is one fixed-size, always big-endian block. The endian byte at
#: offset 8 selects the byte order of the parameter and data sections only.
HEADER_SIZE = 1360
AXIS_COUNT = 8
SUPPORTED_MAJOR_VERSION = 1

#: Header field offsets, in bytes from the start of the file.
ENDIAN_OFFSET = 8
MAJOR_VERSION_OFFSET = 9
MINOR_VERSION_OFFSET = 10
DIMENSION_COUNT_OFFSET = 12
DIMENSIONS_PRESENT_OFFSET = 13
DATA_KIND_OFFSET = 14
INSTRUMENT_OFFSET = 15
TRANSLATE_OFFSET = 16
AXIS_TYPES_OFFSET = 24
UNITS_OFFSET = 32
TITLE_OFFSET = 48
TITLE_SIZE = 124
RANGED_OFFSET = 172
RANGED_SIZE = 4
POINTS_OFFSET = 176
OFFSET_START_OFFSET = 208
OFFSET_STOP_OFFSET = 240
AXIS_START_OFFSET = 272
AXIS_STOP_OFFSET = 336
CREATION_TIME_OFFSET = 400
REVISION_TIME_OFFSET = 404
NODE_NAME_OFFSET = 408
NODE_NAME_SIZE = 16
SITE_OFFSET = 424
SITE_SIZE = 128
AUTHOR_OFFSET = 552
AUTHOR_SIZE = 128
COMMENT_OFFSET = 680
COMMENT_SIZE = 128
AXIS_TITLES_OFFSET = 808
AXIS_TITLE_SIZE = 32
BASE_FREQUENCY_OFFSET = 1064
ZERO_POINT_OFFSET = 1128
REVERSED_OFFSET = 1192
PARAM_START_OFFSET = 1212
PARAM_LENGTH_OFFSET = 1216
LIST_START_OFFSET = 1220
LIST_LENGTH_OFFSET = 1252
DATA_START_OFFSET = 1284
DATA_LENGTH_OFFSET = 1288
TOTAL_SIZE_OFFSET = 1320

#: Endian byte values and the matching ``struct`` prefix.
ENDIAN_CODES = {0: "big", 1: "little"}
ENDIAN_ORDER = {"big": ">", "little": "<"}

#: High two bits of the data-kind byte.
DATA_TYPES = {0: "64Bit Float", 1: "32Bit Float", 2: "Reserved", 3: "Reserved"}
DATA_TYPE_BYTES = {"64Bit Float": 8, "32Bit Float": 4}

#: Low six bits of the data-kind byte.
DATA_FORMATS = {
    1: "One_D",
    2: "Two_D",
    3: "Three_D",
    4: "Four_D",
    5: "Five_D",
    6: "Six_D",
    7: "Seven_D",
    8: "Eight_D",
    12: "Small_Two_D",
    13: "Small_Three_D",
    14: "Small_Four_D",
}
MULTI_DIMENSIONAL_FORMATS = frozenset({2, 3, 4, 5, 6, 7, 8, 12, 13, 14})

#: One byte per axis; only the direct dimension is used by a 1D file.
AXIS_TYPES = {0: "None", 1: "Real", 2: "TPPI", 3: "Complex", 4: "Real_Complex", 5: "Envelope"}

#: Number of stored float sections for a time-domain axis. TPPI is deliberately
#: absent: the references disagree on whether a 1D TPPI file carries a second
#: section, so the reader refuses it instead of guessing.
FID_SECTION_COUNTS = {"Real": 1, "Complex": 2, "Real_Complex": 2}
UNVERIFIED_AXIS_TYPES = frozenset({"None", "TPPI", "Envelope"})

#: One unit descriptor is two bytes: prefix in the high nibble and a "power"
#: nibble (always observed as 1, not interpreted), then the base unit code as a
#: signed byte.
UNIT_SIZE = 2
UNIT_PREFIXES = ("None", "Milli", "Micro", "Nano", "Pico", "Femto", "Atto", "Zepto")
UNIT_PREFIX_EXPONENT = {
    "None": 0,
    "Milli": -3,
    "Micro": -6,
    "Nano": -9,
    "Pico": -12,
    "Femto": -15,
    "Atto": -18,
    "Zepto": -21,
}
BASE_UNITS = {
    0: "None",
    1: "Abundance",
    2: "Ampere",
    3: "Candela",
    4: "Celsius",
    5: "Coulomb",
    6: "Degree",
    7: "Electronvolt",
    8: "Farad",
    9: "Sievert",
    10: "Gram",
    11: "Gray",
    12: "Henry",
    13: "Hertz",
    14: "Kelvin",
    15: "Joule",
    16: "Liter",
    17: "Lumen",
    18: "Lux",
    19: "Meter",
    20: "Mole",
    21: "Newton",
    22: "Ohm",
    23: "Pascal",
    24: "Percent",
    25: "Point",
    26: "Ppm",
    27: "Radian",
    28: "Second",
    29: "Siemens",
    30: "Steradian",
    31: "Tesla",
    32: "Volt",
    33: "Watt",
    34: "Weber",
    35: "Decibel",
    36: "Dalton",
    37: "Thompson",
    38: "Ugeneric",
    39: "LPercent",
    40: "PPT",
    41: "PPB",
    42: "Index",
}

UNIT_SECOND = "Second"
UNIT_PPM = "Ppm"
UNIT_HERTZ = "Hertz"
UNIT_CELSIUS = "Celsius"
UNIT_KELVIN = "Kelvin"
UNIT_TESLA = "Tesla"

#: Parameter section: a 16-byte header, then fixed 64-byte entries.
#: Entry layout: 4 skip, int16 scaler, five 2-byte units, 16-byte value,
#: int32 value type, 28-byte space-padded name.
PARAM_HEADER_SIZE = 16
PARAM_ENTRY_SIZE = 64
PARAM_SCALER_OFFSET = 4
PARAM_UNIT_OFFSET = 6
PARAM_UNIT_COUNT = 5
PARAM_VALUE_OFFSET = 16
PARAM_VALUE_SIZE = 16
PARAM_TYPE_OFFSET = 32
PARAM_NAME_OFFSET = 36
PARAM_NAME_SIZE = 28
PARAM_STRING_SIZE = 16
VALUE_TYPES = {0: "String", 1: "Integer", 2: "Float", 3: "Complex", 4: "Infinity"}

#: Guard against a corrupt header turning the entry count into an enormous loop.
MAX_PARAM_ENTRIES = 100_000

#: Parameter keys the reader looks up. Names in the file are mixed case
#: (``X_SWEEP`` but ``solvent``), so lookups are case-insensitive.
P_X_DOMAIN = "x_domain"
P_X_SWEEP = "x_sweep"
P_X_SWEEP_CLIPPED = "x_sweep_clipped"
P_X_ACQ_TIME = "x_acq_time"
P_X_FREQ = "x_freq"
P_X_OFFSET = "x_offset"
P_X_POINTS = "x_points"
P_X_RESOLUTION = "x_resolution"
P_SAMPLE_ID = "sample_id"
P_SOLVENT = "solvent"
P_EXPERIMENT = "experiment"
P_PROBE_ID = "probe_id"
P_SCANS = "scans"
P_FILTER_FACTOR = "filter_factor"
P_RELAXATION_DELAY = "relaxation_delay"
P_TEMP_GET = "temp_get"
P_FIELD_STRENGTH = "field_strength"
P_X90 = "x90"
P_DECIMATION_RATE = "decimation_rate"

#: Axis written into the Dataset for a time-domain FID.
TIME_UNIT = "s"
AXIS_LABEL = "time"

#: Units of the values the reader derives.
FREQUENCY_UNIT = "Hz"
PPM_UNIT = "ppm"
TEMPERATURE_KELVIN_OFFSET = 273.15

#: Metadata prefix.
META = "jeol."

#: Every fact the reader relies on, with its source and confidence.
#:
#: ``verified`` means a real file or a synthetic file built from these facts
#: plus a test confirms it. ``reported`` means it comes from one reference and
#: is not used to accept data.
SOURCES = {
    "jeolconverter": {
        "url": "https://registry.npmjs.org/jeolconverter/-/jeolconverter-1.0.4.tgz",
        "ref": "jeolconverter 1.0.4 (npm tarball; LICENSE: MIT, 2020 cheminfo)",
        "license": "MIT",
        "track": "A",
        "read_on": "2026-12-19",
        "note": (
            "the original cheminfo/jeolconverter repository returned 404 on "
            "2026-12-19; the published npm tarball is the surviving copy"
        ),
    },
    "nmr-parser": {
        "url": "https://github.com/cheminfo/nmr-parser",
        "ref": "72c926a356d95fd8eb141f2fadd120bd2f59d372 (v3.0.3)",
        "license": "MIT",
        "track": "A",
        "read_on": "2026-12-19",
        "note": "JEOL field semantics and the frequency-domain axis rules",
    },
    "opennmr": {
        "url": "https://pypi.org/project/opennmr/0.14.0/",
        "ref": "0.14.0 (sdist uploaded 2026-12-11)",
        "license": "MIT",
        "track": "A",
        "read_on": "2026-12-19",
        "note": "independent Python reader; confirms the header/section layout",
    },
    "jeol-data-test": {
        "url": "https://github.com/cheminfo/jeol-data-test",
        "ref": "1.0.0",
        "license": "MIT",
        "track": "A",
        "read_on": "2026-12-19",
        "note": "real .jdf files; local cross-check only, never committed",
    },
}

FACTS = (
    {
        "fact": "bytes 0-7 are the ASCII identifier JEOL.NMR",
        "type": "magic",
        "source": "opennmr",
        "confidence": "verified",
    },
    {
        "fact": "the header is a fixed 1360-byte block, always big-endian",
        "type": "offset",
        "source": "jeolconverter",
        "confidence": "verified",
    },
    {
        "fact": "offset 8 is the endian byte: 0 big, 1 little; it applies to the "
        "parameter and data sections, not to the header",
        "type": "enum",
        "source": "jeolconverter",
        "confidence": "verified",
    },
    {
        "fact": "offset 9 major version, offset 10 uint16 minor version",
        "type": "offset",
        "source": "jeolconverter",
        "confidence": "verified",
    },
    {
        "fact": "offset 12 dimension count, offset 13 per-dimension presence bitmask",
        "type": "offset",
        "source": "jeolconverter",
        "confidence": "verified",
    },
    {
        "fact": "offset 14 data kind: high two bits 0=64-bit float, 1=32-bit float; "
        "low six bits 1=One_D, 2=Two_D, 12=Small_Two_D",
        "type": "enum",
        "source": "jeolconverter",
        "confidence": "verified",
    },
    {
        "fact": "offsets 24-31 axis types: 0 None, 1 Real, 2 TPPI, 3 Complex, "
        "4 Real_Complex, 5 Envelope",
        "type": "enum",
        "source": "nmr-parser",
        "confidence": "verified",
    },
    {
        "fact": "offsets 32-47 eight unit descriptors, two bytes each: prefix nibble, "
        "power nibble, signed base-unit code",
        "type": "offset",
        "source": "jeolconverter",
        "confidence": "verified",
    },
    {
        "fact": "offset 48 char[124] title; offsets 424/552/680 char[128] site, "
        "author, comment; offsets 808+ 8 x char[32] axis titles",
        "type": "offset",
        "source": "jeolconverter",
        "confidence": "verified",
    },
    {
        "fact": "offset 176 eight uint32 point counts; 208/240 eight uint32 start/stop "
        "indices; 272/336 eight float64 axis start/stop values",
        "type": "offset",
        "source": "jeolconverter",
        "confidence": "verified",
    },
    {
        "fact": "offsets 400 and 404 packed creation and revision dates: year = 1990 + "
        "b0 >> 1, month = ((b0 & 1) << 3) | (b1 >> 5), day = b2 & 31",
        "type": "algorithm",
        "source": "jeolconverter",
        "confidence": "verified",
    },
    {
        "fact": "offset 1212 uint32 parameter start, 1216 uint32 parameter length, "
        "1284 uint32 data start, 1288 uint64 data length",
        "type": "offset",
        "source": "jeolconverter",
        "confidence": "verified",
    },
    {
        "fact": "the parameter block starts with uint32 entry size, low index, high "
        "index and total size; entry size is 64 in every observed file",
        "type": "offset",
        "source": "jeolconverter",
        "confidence": "verified",
    },
    {
        "fact": "parameter entry: 4 skip, int16 scaler, five 2-byte units, 16-byte "
        "value, int32 value type, char[28] name padded with spaces",
        "type": "offset",
        "source": "jeolconverter",
        "confidence": "verified",
    },
    {
        "fact": "value types: 0 String char[16], 1 Integer int32, 2 Float float64, "
        "3 Complex two float64, 4 Infinity int32",
        "type": "enum",
        "source": "jeolconverter",
        "confidence": "verified",
    },
    {
        "fact": "parameter names are mixed case in the file; lookups must ignore case",
        "type": "boundary",
        "source": "opennmr",
        "confidence": "verified",
    },
    {
        "fact": "data start holds float32 or float64 in file byte order, one direct "
        "section for Real and two sections (real then imaginary) for "
        "Complex/Real_Complex, dataPoints[0] values each",
        "type": "offset",
        "source": "opennmr",
        "confidence": "verified",
    },
    {
        "fact": "for a 1D FID the x unit is Second, X_SWEEP is the spectral width in "
        "Hz and X_ACQ_TIME equals points / X_SWEEP",
        "type": "algorithm",
        "source": "opennmr",
        "confidence": "verified",
    },
    {
        "fact": "a processed 1D spectrum uses x unit Ppm and clips the stored points "
        "through dataOffsetStart/Stop; its axis reconstruction is not implemented",
        "type": "boundary",
        "source": "nmr-parser",
        "confidence": "reported",
    },
    {
        "fact": "2D data are stored in 32 x 32 (Two_D) or 4 x 4 (Small_Two_D) "
        "submatrices; not implemented",
        "type": "boundary",
        "source": "opennmr",
        "confidence": "reported",
    },
)
