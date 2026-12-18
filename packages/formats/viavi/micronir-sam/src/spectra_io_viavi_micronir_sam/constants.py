"""Constants of the VIAVI MicroNIR ``.sam`` container.

The container is a .NET ``BinaryWriter`` stream: a small binary header (strings
are 7-bit-length-prefixed) followed by two ``float64`` arrays. The layout below
is a **header reverse engineering** result recorded by the community; no vendor
sample is committed and no vendor documentation was available, so the reader is
``experimental`` and every layout fact is ``reported``, never ``verified``.

Nothing here reproduces vendor code; only the byte layout is described.
"""

from __future__ import annotations

#: Suffix claimed by this plugin.
EXTENSIONS = (".sam",)

#: First bytes of the container: length 4 followed by the ASCII tag ``MNIR``.
MAGIC_TAG = b"MNIR"
MAGIC_LENGTH_PREFIX = 4
MAGIC = bytes([MAGIC_LENGTH_PREFIX]) + MAGIC_TAG

#: .NET DateTime ticks (100 ns) between 0001-01-01 and the Unix epoch, and the
#: mask that drops the two DateTimeKind bits from a serialized tick value.
TICKS_AT_UNIX_EPOCH = 621_355_968_000_000_000
TICKS_MASK = (1 << 62) - 1

#: Mask that keeps the low 7 bits of a .NET length prefix byte.
VARINT_MASK = 0x7F
VARINT_CONTINUATION = 0x80
VARINT_MAX_BYTES = 5

#: Channel counts of the shipped MicroNIR models. The reader always trusts the
#: counts in the header and only uses these as a sanity ceiling.
DEFAULT_CHANNEL_COUNT = 125
DEFAULT_RAW_PIXEL_COUNT = 128
MAX_CHANNEL_COUNT = 4096

#: How the wavelength axis is obtained: the header stores only the first and the
#: last wavelength, so the axis is interpolated.
WAVELENGTH_SOURCE = "interpolated_from_endpoints"

#: Role of the raw single-beam array. ``Signal.role`` is an open string, so a
#: vendor-specific role is allowed; ``raw`` is the narrowest honest label.
ROLE_RAW = "raw"

#: Confidence of every layout fact in this module.
CONFIDENCE = "reported"

#: Message fragment used by every rejection; it names the supported workaround.
EXPORT_SUGGESTION = (
    "Export the measurement from MicroNIR Pro as CSV and read it with the "
    "viavi-micronir-csv plugin."
)
