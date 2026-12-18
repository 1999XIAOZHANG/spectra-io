"""Constants of the Agilent/Varian VNMR ``fid`` + ``procpar`` layout.

An Agilent/Varian NMR experiment is a directory (commonly ``<name>.fid/``):

    <name>.fid/
        fid       binary time-domain data with a 32-byte file header and
                  28-byte block headers
        procpar   ASCII parameter file (one ``name value ...`` line per para)

This module is the single source of truth for the layout. Sources and
confidence levels are recorded in ``docs/provenance.md``.
"""

from __future__ import annotations

#: Dataset directory suffix. VnmrJ commonly saves 1D data as ``<name>.fid/``.
EXTENSIONS = (".fid",)

#: Required top-level entries.
DIRECTORY_ENTRIES = ("fid", "procpar")

#: ``VDataFileHead`` length: 6 int32 + 2 int16 + 1 int32.
FILE_HEADER_BYTES = 32

#: ``VDataBlockHead`` length: scale/status/index/mode (4 int16), ctcount (i32),
#: lpval/rpval/lvl/tlt (4 float32).
BLOCK_HEADER_BYTES = 28

#: Status flag bits (``VDataFileHead.status`` and ``VDataBlockHead.status``).
STATUS_DATA = 0x0008
STATUS_SPEC = 0x0010
STATUS_32 = 0x0020
STATUS_FLOAT = 0x0080
STATUS_COMPLEX = 0x0100
STATUS_HYPERCOMPLEX = 0x0200
STATUS_16 = 0x0400
STATUS_MOTOROLA = 0x0800

#: Fallback item size (bytes) to dtype suffix when no status bit matches.
ITEM_SIZE_DTYPES = {1: "i1", 2: "i2", 4: "i4"}

#: ``procpar`` keys used by the reader.
PROCPAR_REQUIRED = ("sw",)
PROCPAR_KEYS = (
    "sw",
    "np",
    "sfrq",
    "dfrq",
    "tn",
    "dn",
    "tof",
    "nt",
    "d1",
    "seqfil",
    "solvent",
    "temp",
)

#: ``procpar`` keys that identify a Varian parameter file in a directory probe.
PROCPAR_MARKERS = frozenset(
    {"sw", "np", "sfrq", "tn", "dn", "tof", "nt", "d1", "seqfil", "solvent", "temp"}
)

#: Axis unit for the raw FID.
TIME_UNIT = "s"

#: Human readable vendor and producer strings.
VENDOR = "Agilent/Varian"
PRODUCER = "Agilent/Varian VnmrJ"
