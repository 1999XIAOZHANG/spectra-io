"""Constants of the Bruker BES3T and legacy ESP EPR formats.

This module is the single source of truth for the byte structure. BES3T is a
descriptor (``.DSC``) + raw data (``.DTA``) pair; the legacy ESP/WinEPR format
is a parameter file (``.par``) + raw data (``.spc``) pair. Both are EPR formats
that share the ``.spc``/``.dsc`` extensions with unrelated instruments, so the
reader is only registered for the descriptor side of each pair and never claims
a bare ``.spc`` or ``.dta`` file.

Sources and confidence levels are recorded in ``docs/provenance.md``.
"""

from __future__ import annotations

#: Descriptor extensions. ``.dsc`` is deliberately **not** listed: it is also a
#: common thermal-analysis extension (TA DSC), so a BES3T descriptor is only
#: claimed when its content carries ``#DESC`` + ``IKKF``. ``.dta``/``.spc`` are
#: data-only siblings; they are found through their descriptor, never sniffed.
EXTENSIONS = (".par",)

#: BES3T descriptor files start with a section header such as ``#DESC 1.0``.
MAGIC_BES3T = b"#DESC"

#: BES3T layer headers. Keys inside a layer are ``KEY<TAB>value``.
BES3T_SECTIONS = frozenset({"DESC", "SPL", "DSL", "MHL"})

#: Device block header inside the ``DSL`` layer: ``.DVC name, version``.
BES3T_DEVICE_PREFIX = ".DVC"

#: ``BSEQ`` byte order tags.
BES3T_BYTE_ORDERS = {"BIG": ">", "LIT": "<"}

#: ``IRFMT``/``IIFMT`` item formats: (numpy base dtype, bytes per item).
BES3T_ITEM_FORMATS = {
    "C": ("i1", 1),
    "S": ("i2", 2),
    "I": ("i4", 4),
    "F": ("f4", 4),
    "D": ("f8", 8),
}

#: ``IKKF`` complex-data tags. ``CPLX`` is the documented spelling; some
#: converters write ``COMPLEX``.
BES3T_REAL = "REAL"
BES3T_COMPLEX_TAGS = frozenset({"CPLX", "COMPLEX"})

#: Axis types. We only reconstruct linear (``IDX``) axes and reject NTUP.
BES3T_AXIS_LINEAR = "IDX"
BES3T_AXIS_NONLINEAR = "IGD"
BES3T_AXIS_NTUP = "NTUP"

#: Keys required in the ``DESC`` layer before the pair can be read.
BES3T_REQUIRED_DESC_KEYS = ("XPTS", "IRFMT", "IKKF", "BSEQ")

#: Legacy ESP parameter keys that identify a parameter file. A ``.par`` file
#: is only treated as ESP when it starts with (or contains) one of these keys.
ESP_PAR_MARKERS = ("DSRC", "JSS", "ANZ", "DOS", "XPTS", "GST", "HCF", "RES")

#: WinEPR/Simfonia writes ``DOS`` and stores float32 little-endian; older
#: ESP/ECS (OS-9/Aspect) stores int32 big-endian.
ESP_WINEPR_DTYPE = ("<f4", 4)
ESP_LEGACY_DTYPE = (">i4", 4)

#: ``JSS`` flag bits.
ESP_BIT_COMPLEX = 1 << 4  # bit 5, value 16
ESP_BIT_2D = 1 << 12  # bit 13, value 4096

#: ``XPTS``/``YPTS``/``ZPTS`` axis keys.
BES3T_AXIS_KEYS = {
    "x": ("XPTS", "XMIN", "XWID", "XUNI", "XTYP"),
    "y": ("YPTS", "YMIN", "YWID", "YUNI", "YTYP"),
    "z": ("ZPTS", "ZMIN", "ZWID", "ZUNI", "ZTYP"),
}

#: Magnetic-field units normalised to millitesla.
FIELD_TO_MT = {"G": 0.1, "GAUSS": 0.1, "MT": 1.0, "T": 1000.0}

#: Time units normalised to seconds.
TIME_TO_S = {"S": 1.0, "MS": 1e-3, "US": 1e-6, "\u00b5S": 1e-6, "NS": 1e-9}

#: Other units kept as-is (canonical spelling).
PASSTHROUGH_UNITS = {
    "HZ": "Hz",
    "KHZ": "kHz",
    "MHZ": "MHz",
    "GHZ": "GHz",
    "PPM": "ppm",
    "DEG": "deg",
    "V": "V",
    "MV": "mV",
    "POINTS": "points",
    "PTS": "points",
}

#: Human readable vendor name used in provenance and messages.
VENDOR = "Bruker"
