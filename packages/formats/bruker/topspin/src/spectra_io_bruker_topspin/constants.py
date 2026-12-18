"""Constants of the Bruker TopSpin NMR dataset layout (``<name>.d/``).

A TopSpin dataset is a directory, not a file:

    <name>.d/
        acqus                 acquisition parameters (ASCII, ##KEY= value)
        fid | ser             raw time-domain data (int32, interleaved re/im)
        pdata/<procno>/procs  processing parameters
        pdata/<procno>/1r     processed real spectrum (int32)
        pdata/<procno>/1i     processed imaginary spectrum (optional)

This module is the single source of truth for the layout and the parameter
keys the reader relies on. Sources are recorded in ``docs/provenance.md``.
"""

from __future__ import annotations

#: The dataset directory suffix.
EXTENSIONS = (".d",)

#: Required top-level entries: ``acqus`` plus either ``fid`` or ``ser``.
DIRECTORY_ENTRIES = ("acqus", ("fid", "ser"))

#: Subdirectory holding processed data, and the default processing number.
PDATA_DIR = "pdata"
DEFAULT_PROCESSING_NUMBER = "1"
PROCESSED_REAL = "1r"
PROCESSED_IMAG = "1i"
PROCESSING_PARAMS = "procs"

#: Acquisition parameter file and raw data names.
ACQUISITION_PARAMS = "acqus"
FID_FILE = "fid"
SER_FILE = "ser"

#: ``BYTORDA`` / ``BYTORDP`` byte order: 0 = little-endian, 1 = big-endian.
BYTE_ORDERS = {0: "<", 1: ">"}

#: Raw data item size in bytes (Bruker stores 32-bit integers).
ITEM_SIZE = 4

#: ``acqus`` keys used to build the time axis and the metadata summary.
ACQUS_REQUIRED = ("SW_h",)
ACQUS_KEYS = (
    "TD",
    "SW_h",
    "SW",
    "SFO1",
    "BF1",
    "O1",
    "BYTORDA",
    "AQ_mod",
    "DSPFVS",
    "DECIM",
    "NUC1",
    "PULPROG",
    "SOLVENT",
    "DATE",
    "TIME",
    "TITLE",
)

#: ``procs`` keys used to build the ppm axis.
PROCS_REQUIRED = ("SI", "SW_p", "OFFSET")
PROCS_KEYS = (
    "SI",
    "SW_p",
    "SF",
    "SFO1",
    "OFFSET",
    "BYTORDP",
    "NC_proc",
    "AXN",
    "WDW",
    "LB",
    "PHC0",
    "PHC1",
)

#: Axis units used by the NMR roles.
TIME_UNIT = "s"
FREQUENCY_UNIT = "ppm"

#: Human readable vendor and producer strings.
VENDOR = "Bruker"
PRODUCER = "Bruker TopSpin"
