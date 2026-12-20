"""Byte layout constants for Agilent ChemStation ``.ch`` / ``.uv`` files.

This module is the single source of truth for every offset, type code and data
marker the plugin uses. Offsets are absolute from the start of the file.

The layout facts come from public documentation of the ChemStation header and
from Agilent's format notes; the reference implementations were read only for
format facts, never copied.
"""

from __future__ import annotations

FORMAT_NAME = "agilent-chemstation"
PRODUCER = "Agilent Technologies"

#: The core probe reads at most this many bytes, so a detector can never see
#: beyond it. Header fields at higher offsets must be validated by the reader.
PROBE_BYTES = 4096

#: ``.ch`` files start their data body after this many bytes.
CH_HEADER_SIZE = 0x1800
#: ``.uv`` files start their first segment after this many bytes.
UV_HEADER_SIZE = 0x1000

# --------------------------------------------------------------------------- #
# shared string fields
# --------------------------------------------------------------------------- #
OFFSET_TYPE_NUMBER = 0x146
OFFSET_TYPE_NAME = 0x15B
OFFSET_NOTEBOOK = 0x35A
OFFSET_PARENT = 0x758
OFFSET_DATE = 0x957
OFFSET_MODULE = 0x9BC
OFFSET_LC = 0x9E5
OFFSET_METHOD = 0xA0E
OFFSET_INSTRUMENT = 0xC11
OFFSET_UV_UNITS = 0xC15
OFFSET_UV_CHANNEL = 0xC40
OFFSET_FIRMWARE = 0xEDA
OFFSET_SOFTWARE = 0xE11
OFFSET_UV_VIAL = 0xFD7
#: ``.ch`` only; beyond the 4096-byte probe window, so the detector cannot use it.
OFFSET_UNITS = 0x104C
#: ``.ch`` only; beyond the 4096-byte probe window.
OFFSET_SIGNAL = 0x1075

#: The detector needs at least the type code and type name, so it rejects a
#: head shorter than this before reading any field.
DETECTOR_MIN_BYTES = 0x180

#: Offsets a detector may inspect. They are all below the 4096-byte probe
#: window, so a detector never depends on bytes the core does not read.
DETECTOR_CH_OFFSETS = (OFFSET_NOTEBOOK, OFFSET_METHOD, OFFSET_INSTRUMENT)
DETECTOR_UV_OFFSETS = (OFFSET_UV_CHANNEL, OFFSET_UV_VIAL)

# --------------------------------------------------------------------------- #
# numeric header fields
# --------------------------------------------------------------------------- #
OFFSET_UV_FOOTER = 0x104
OFFSET_UV_X_LABELS = 0x116
#: Point count of a 179/181 ``.ch`` file (u32 BE).
OFFSET_COUNT = 0x116
#: First and last retention time; f32 BE for 179/181, u32 BE for 130/30.
OFFSET_FIRST_RT = 0x11A
OFFSET_LAST_RT = 0x11E
#: Scaling factor (f64 BE). It lives past PROBE_BYTES in a ``.ch`` header, so
#: only the reader can validate it.
OFFSET_SCALING = 0x127C

# --------------------------------------------------------------------------- #
# type codes
# --------------------------------------------------------------------------- #
TYPE_FLOAT64_FID = "179"
TYPE_FLOAT64_FID_NO_OFFSET = "181"
TYPE_SEGMENTED_UV = "130"
TYPE_SEGMENTED_CAD = "30"
TYPE_UV_SPECTRUM = "131"

CH_TYPES_FLOAT64 = frozenset({TYPE_FLOAT64_FID, TYPE_FLOAT64_FID_NO_OFFSET})
CH_TYPES_SEGMENTED = frozenset({TYPE_SEGMENTED_UV, TYPE_SEGMENTED_CAD})
UV_TYPES = frozenset({TYPE_UV_SPECTRUM})
SUPPORTED_TYPES = CH_TYPES_FLOAT64 | CH_TYPES_SEGMENTED | UV_TYPES

#: Type codes that appear in third-party support lists but have no public
#: layout. They are rejected explicitly instead of being guessed.
UNSUPPORTED_CH_TYPES = frozenset({"8", "81"})

TYPE_NAMES = frozenset({"GC DATA FILE", "LC DATA FILE"})

# --------------------------------------------------------------------------- #
# data bodies
# --------------------------------------------------------------------------- #
#: Every 130/30 segment starts with this label byte.
SEGMENT_LABEL_CH = 16
#: Every ``.uv`` segment starts with this 16-bit label.
SEGMENT_LABEL_UV = 67
#: A two-byte marker that introduces a new absolute int32 base value.
ABSOLUTE_BASE_MARKER = b"\x80\x00"  # big-endian 0x8000 (``.ch`` 130/30)
ABSOLUTE_BASE_MARKER_LE = b"\x00\x80"  # little-endian 0x8000 (``.uv`` 131)

CH_TERMINATOR = b"\x00\x00"
UV_TERMINATOR = b"\x00\x00\x00\x00"

#: ``label`` (2) + ``seg_len`` (2) + ``time`` (4) + low/high/step (6) + 8 bytes.
UV_SEGMENT_HEADER_SIZE = 22
#: One segment header plus the four-byte trailer is the smallest valid body.
UV_MIN_BODY_BYTES = UV_SEGMENT_HEADER_SIZE + len(UV_TERMINATOR)

#: Wavelengths are stored as integer twentieths of a nanometre.
WAVELENGTH_SCALE = 20.0
RT_MS_PER_MINUTE = 60000.0

#: ``.uv`` segment times are milliseconds. A same-instrument ChemStation CSV
#: export of the captured sample read ``12.9553333333334`` min for the raw
#: stamp ``777320`` and ``0.002`` min for the first scan, so
#: ``raw / 60000`` is the conversion. The header has no field for it, therefore
#: the reader only applies the factor when the stamps themselves are consistent
#: with milliseconds (see ``UV_MAX_TIME_MINUTES``).
UV_TIME_RAW_PER_MINUTE = RT_MS_PER_MINUTE
#: Plausibility ceiling for a converted ``.uv`` retention time (24 h). A span
#: past it is not trusted as milliseconds and the raw axis is kept.
UV_MAX_TIME_MINUTES = 24.0 * 60.0

MAX_STRING_CHARS = 127
#: Guard against pathological delta chains; real signals stay far below this.
MAX_REASONABLE_VALUE = 2**63

EXTENSIONS = (".ch", ".uv")

SUGGESTION = "Export the signal from ChemStation/OpenLab as CSV or JCAMP-DX and read that instead."
