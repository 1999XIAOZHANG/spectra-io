"""Constants of the FOSS WinISI / ISIscan native container.

This file is the single source of truth for the layout. Offsets are bytes,
values are little endian. See docs/formats/foss/winisi.md for the evidence
behind every field and its confidence level.
"""

from __future__ import annotations

#: File extensions of the native container.
EXTENSIONS = (".nir", ".cal")

#: The header is 0x380 bytes; sample blocks follow.
HEADER_BYTES = 0x380

#: ``file kind`` word: 1 = spectra only, 2 = spectra and constituents.
FILE_TYPES = {1: "spectra", 2: "calibration"}

#: Fixed header offsets.
OFFSET_FILE_TYPE = 0x00
OFFSET_LIVE_SAMPLES = 0x02
OFFSET_DELETED_SAMPLES = 0x04
OFFSET_POINTS = 0x06
OFFSET_CONSTITUENTS = 0x08
OFFSET_DOS_DATE = 0x0A
OFFSET_UNIX_TIME = 0x0C
OFFSET_FILE_ID = 0x12
LENGTH_FILE_ID = 71
OFFSET_MASTER_SERIAL = 0x59
LENGTH_MASTER_SERIAL = 9
OFFSET_MOISTURE_BASIS = 0x62
OFFSET_MATH_TREATMENT = 0x64
MATH_TERMS = 9
OFFSET_INSTRUMENT_TYPE = 0x80
OFFSET_MODEL = 0x82
LENGTH_MODEL = 21
OFFSET_INSTRUMENT_SERIAL = 0x97
LENGTH_INSTRUMENT_SERIAL = 9
OFFSET_SEGMENTS = 0xA0
OFFSET_SEGMENT_POINTS = 0xA2
MAX_SEGMENTS = 20
OFFSET_SPACING_MODE = 0xCA
OFFSET_SEGMENT_STARTS = 0xCC
OFFSET_SEGMENT_STEPS = 0xE8
OFFSET_SEGMENT_ENDS = 0x104
MAX_SEGMENT_VALUES = 7
OFFSET_CONSTITUENT_NAMES = 0x180
CONSTITUENT_SLOTS = 32
LENGTH_CONSTITUENT_NAME = 16

#: Sample block layout: a 256 byte header, the spectrum padded to a multiple
#: of 128 bytes, then 32 float32 constituent values.
SAMPLE_HEADER_BYTES = 256
SPECTRUM_ALIGNMENT = 128
CONSTITUENT_BYTES = 4

#: Trailing index: one 16 byte entry per sample block.
TRAILER_ENTRY_BYTES = 16

#: Sample header offsets, relative to the start of the block.
SAMPLE_OFFSET_NUMBER = 0
LENGTH_SAMPLE_NUMBER = 13
SAMPLE_OFFSET_SEQUENCE = 13
SAMPLE_OFFSET_DELETED = 15
SAMPLE_OFFSET_DOS_DATE = 16
SAMPLE_OFFSET_PRODUCT_CODE = 18
SAMPLE_OFFSET_CLIENT = 20
LENGTH_CLIENT = 9
SAMPLE_OFFSET_IDS = 29
SAMPLE_ID_LENGTHS = (50, 50, 51)
SAMPLE_OFFSET_OPERATOR = 180
LENGTH_OPERATOR = 32
SAMPLE_OFFSET_UNIX_TIME = 214

#: Instrument type word -> model family.
INSTRUMENT_TYPES = {
    9: "6500",
    11: "5000",
    29: "DS",
}

#: Moisture basis word.
MOISTURE_BASIS = {
    0: "dry_matter",
    1: "as_received",
}

#: ASCII markers that pin a WinISI / ISIscan file.
SIGNATURE_MARKERS = (b"ISISCAN", b"NIRSYSTEMS")

#: The DS-series benches carry no marker; the model at 0x82 pins them instead.
DS_SERIES_MODEL_PREFIX = b"NIRS DS"

#: A zero constituent value means "missing", so it is not a real target.
CONSTITUENT_MISSING_SENTINEL = 0.0
