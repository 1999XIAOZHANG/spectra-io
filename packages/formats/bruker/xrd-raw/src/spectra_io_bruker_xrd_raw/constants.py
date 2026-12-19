"""Constants of the Bruker AXS RAW (``.raw``) powder-diffraction format.

This file is the single source of truth for the byte layout. Every fact is
recorded in ``docs/formats/bruker/xrd-raw.md`` and ``docs/provenance.md`` with
its source, version and confidence.

Two independent public implementations agree on the structure and disagree on
the absolute offsets, which is itself the important fact: RAW v4 after the
preamble is a chain of segments, so a fixed table of offsets only describes the
one file it was measured on. The reader therefore walks the chain and uses the
fixed offsets below only where the format really fixes them (the preamble) or
as a documented fallback (the anode symbol).

No code was copied from either reference; only byte offsets and enumerations
were taken, and they are listed here as facts.
"""

from __future__ import annotations

#: Suffix claimed by this plugin. It is weak evidence on purpose: a future
#: Thermo/Waters ``.raw`` reader with a magic number must win.
EXTENSIONS = (".raw",)

#: Version magic -> vendor version number. Longest first so ``RAW1.01`` is not
#: read as a shorter prefix. ``RAW `` (v1) is the version no public description
#: of exists; it is matched only so the reader can refuse it by name.
VERSIONS = (
    (b"RAW4.00", 4),
    (b"RAW1.01", 3),
    (b"RAW2", 2),
    (b"RAW ", 1),
)

MAGIC_V4 = b"RAW4.00"
MAGIC_V3 = b"RAW1.01"
MAGIC_V2 = b"RAW2"
MAGIC_V1 = b"RAW "

#: Every signature the plugin recognises. v1 to v3 are claimed so the reader
#: can raise an explicit, actionable error instead of leaving them unknown.
MAGIC = (MAGIC_V4, MAGIC_V3, MAGIC_V2, MAGIC_V1)

#: The only version this release reads.
SUPPORTED_VERSION = 4

#: Fixed preamble: 8-byte magic (with its NUL), uint32 flag, 8-byte date and
#: 8-byte time strings, then padding up to the first segment.
PREAMBLE_SIZE = 61
DATE_OFFSET = 12
DATE_SIZE = 8
TIME_OFFSET = 20
TIME_SIZE = 8

#: A segment starts with (uint32 type, uint32 length), length included.
SEGMENT_HEADER_SIZE = 8

#: Segment types the reader understands. Type 50 only occurs inside a range
#: header; 0 and 160 are not segments but the marker that a range follows.
SEGMENT_KEYVALUE = 10
SEGMENT_SOURCE = 30
SEGMENT_DRIVE = 50
RANGE_MARKERS = frozenset({0, 160})

#: Key/value segment: uint32 skip, char[24] key, then the value.
SEGMENT_KEY_OFFSET = 12
SEGMENT_KEY_SIZE = 24
SEGMENT_VALUE_OFFSET = 36

#: Source segment: 64 bytes skip, five float64 tube wavelengths (mean, Kalpha1,
#: Kalpha2, Kbeta, Kalpha2/Kalpha1 ratio), then the four-character anode.
SOURCE_WAVELENGTHS_OFFSET = 72
SOURCE_WAVELENGTH_COUNT = 5
SOURCE_ANODE_OFFSET = 116
SOURCE_ANODE_SIZE = 4

#: The reference layout puts the anode symbol at absolute offset 0x01A8.
#: This is a fallback for a file with no source segment, not the primary path.
ANODE_OFFSET = 0x01A8
ANODE_SIZE = 4

#: Range header fields, relative to the range marker. ``RANGE_START_OFFSET``
#: anchors the block the reference description calls ``p``.
RANGE_SCAN_TYPE_OFFSET = 32
RANGE_SCAN_TYPE_SIZE = 24
RANGE_START_OFFSET = 72
RANGE_STEP_OFFSET = 80
RANGE_POINTS_OFFSET = 88
RANGE_STEP_TIME_OFFSET = 92
RANGE_GENERATOR_OFFSET = 100
RANGE_WAVELENGTH_OFFSET = 112
RANGE_DATUM_SIZE_OFFSET = 136
RANGE_HEADER_SIZE_OFFSET = 140
RANGE_DRIVES_OFFSET = 160

#: Drive record inside a range header: uint32 flag, char[24] name, 20 skipped
#: bytes, then the float64 position the drive sat at.
DRIVE_FLAG_OFFSET = 8
DRIVE_NAME_OFFSET = 12
DRIVE_NAME_SIZE = 24
DRIVE_POSITION_OFFSET = 56
DRIVE_RECORD_SIZE = 64

#: A datum holds at least the float32 intensity; the rest is stepped over.
MIN_DATUM_SIZE = 4

#: Runaway guards for numbers a corrupt header can make enormous.
MAX_RANGES = 4096
MAX_HEADER_SIZE = 1 << 20

#: Axis written into the Dataset.
AXIS_LABEL = "2Theta"
AXIS_UNIT = "deg"
COUNTS_UNIT = "counts"

#: Drive names whose stepped axis is the diffraction angle 2theta.
TWO_THETA_DRIVES = frozenset({"2theta", "twotheta"})

#: Drive names that are recognisably not 2theta, with what each one measures.
OTHER_DRIVES = {
    "theta": "a rocking curve about theta with the detector fixed",
    "omega": "a rocking curve about omega with the detector fixed",
    "chi": "a chi tilt, one arc of a pole figure",
    "khi": "a chi tilt, one arc of a pole figure",
    "phi": "a phi rotation, one ring of a pole figure",
    "psi": "a psi tilt, as measured for residual stress",
    "zdrive": "a specimen height scan",
    "z": "a specimen height scan",
    "beamtranslation": "a translation of the beam across the specimen",
    "divergenceslit": "a divergence-slit opening scan",
}

#: Scan-type strings whose abscissa is 2theta.
TWO_THETA_SCAN_TYPES = frozenset(
    {
        "locked coupled",
        "unlocked coupled",
        "unlocked coupled hr xrd",
        "detector scan",
    }
)

#: Scan-type strings that are recognisably not a theta-2theta profile.
OTHER_SCAN_TYPES = {
    "rocking curve": "a rocking curve about theta with the detector fixed",
    "chi scan": "a chi tilt, one arc of a pole figure",
    "phi scan": "a phi rotation, one ring of a pole figure",
    "x scan": "a specimen translation in x",
    "y scan": "a specimen translation in y",
    "z scan": "a specimen height scan",
    "psi scan": "a psi tilt, as measured for residual stress",
    "hkl scan": "a scan along one hkl direction in reciprocal space",
    "reciprocal-space scan": "a reciprocal-space map, which is a surface",
}

#: Anode symbol -> Kalpha1 / Kalpha2 / Kbeta wavelengths in angstrom, plus the
#: weighted Kalpha mean and the Kalpha2/Kalpha1 intensity ratio. Physical
#: constants from the International Tables for Crystallography, volume C.
ANODE_WAVELENGTHS = {
    "Cu": {
        "kalpha_mean": 1.541874,
        "kalpha1": 1.540598,
        "kalpha2": 1.544426,
        "kbeta": 1.392250,
        "kalpha2_kalpha1_ratio": 0.5,
    },
    "Mo": {
        "kalpha_mean": 0.711464,
        "kalpha1": 0.709319,
        "kalpha2": 0.713609,
        "kbeta": 0.632305,
        "kalpha2_kalpha1_ratio": 0.5,
    },
    "Co": {
        "kalpha_mean": 1.790260,
        "kalpha1": 1.788996,
        "kalpha2": 1.792850,
        "kbeta": 1.620830,
        "kalpha2_kalpha1_ratio": 0.5,
    },
    "Fe": {
        "kalpha_mean": 1.938013,
        "kalpha1": 1.936046,
        "kalpha2": 1.939980,
        "kbeta": 1.757462,
        "kalpha2_kalpha1_ratio": 0.5,
    },
    "Cr": {
        "kalpha_mean": 2.291712,
        "kalpha1": 2.289760,
        "kalpha2": 2.293663,
        "kbeta": 2.084920,
        "kalpha2_kalpha1_ratio": 0.5,
    },
    "Ag": {
        "kalpha_mean": 0.561617,
        "kalpha1": 0.559420,
        "kalpha2": 0.563813,
        "kbeta": 0.497082,
        "kalpha2_kalpha1_ratio": 0.5,
    },
}

#: Confidence of the layout facts, mirrored in docs/provenance.md.
CONFIDENCE = "reported"
