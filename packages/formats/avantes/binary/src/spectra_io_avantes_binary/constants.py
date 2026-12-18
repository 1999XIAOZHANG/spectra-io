"""Constants of the Avantes binary acquisitions.

This file is the single source of truth for both generations of the binary
layout: the AvaSoft 6/7 legacy record and the AvaSoft 8 container. Offsets are
in bytes, values are little endian. See docs/formats/avantes/binary.md for the
evidence behind every constant and its confidence level.
"""

from __future__ import annotations

#: File extensions handled by this plugin.
EXTENSIONS = (
    ".trm",
    ".abs",
    ".roh",
    ".drk",
    ".ref",
    ".raw8",
    ".irr8",
    ".rwd8",
    ".abs8",
    ".trm8",
    ".rfl8",
    ".rir8",
    ".rmn8",
    ".rmd8",
)

#: The format signature of the AvaSoft 8 container.
MAGIC = (b"AVS82", b"AVS84")

#: Legacy AvaSoft 6/7 header size in bytes; the payload starts right after it.
LEGACY_HEADER_BYTES = 400

#: ``version_id`` stored as the first float32; 70 is the only observed value.
LEGACY_VERSION_OFFSET = 0
LEGACY_VERSION_ID = 70.0

#: The five wavelength polynomial coefficients a0..a4.
LEGACY_COEFFICIENTS_OFFSET = 296
LEGACY_COEFFICIENTS = 5

#: First and last pixel covered by the spectrum, stored as float32.
LEGACY_FIRST_PIXEL_OFFSET = 316
LEGACY_LAST_PIXEL_OFFSET = 320

#: Measure mode word.
LEGACY_MEASURE_MODE_OFFSET = 324

#: Processed legacy modes store three interleaved channels per pixel.
LEGACY_PROCESSED_CHANNELS = 3

#: Bytes of the AvaSoft 8 fixed header, and the minimal size a subfile needs.
AVS8_HEADER_BYTES = 322
AVS8_MIN_SUBFILE_BYTES = 328

#: Byte that holds the number of subfiles, right after the five magic bytes.
AVS8_COUNT_OFFSET = 5

#: Subfile header fields, relative to the start of the subfile.
AVS8_LENGTH_OFFSET = 0
AVS8_MODE_OFFSET = 5
AVS8_START_PIXEL_OFFSET = 83
AVS8_STOP_PIXEL_OFFSET = 85

#: Four float32 vectors follow the header: x, scope, dark, reference.
AVS8_PAYLOAD_OFFSET = 322
AVS8_PAYLOAD_VECTORS = 4

#: The next subfile starts at ``subfile_start + length + trailer``.
AVS8_TRAILER_BYTES = 10

#: Legacy extension -> measurement mode.
LEGACY_MODES = {
    ".trm": "transmittance",
    ".abs": "absorbance",
    ".roh": "raw_scope",
    ".drk": "dark_reference",
    ".ref": "white_reference",
}

#: AvaSoft 8 measurement mode byte -> mode name.
AVS8_MODES = {
    0: "raw_scope",
    1: "absorbance",
    2: "transmittance",
    3: "reflectance",
    4: "irradiance",
}

#: AvaSoft 8 suffix -> mode the extension implies, for mismatch warnings.
AVS8_EXPECTED_MODES = {
    ".raw8": "raw_scope",
    ".rwd8": "raw_scope",
    ".abs8": "absorbance",
    ".trm8": "transmittance",
    ".rfl8": "reflectance",
    ".irr8": "irradiance",
    ".rir8": "irradiance",
}

#: Modes whose primary signal needs the white and dark channels.
PROCESSED_MODES = ("absorbance", "transmittance", "reflectance")

#: Unit of the primary signal per mode.
MODE_UNITS = {
    "absorbance": "AU",
    "transmittance": "%",
    "reflectance": "%",
}
