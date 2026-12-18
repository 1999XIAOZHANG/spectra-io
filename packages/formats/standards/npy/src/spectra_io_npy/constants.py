"""Constants of the NumPy .npy container.

The .npy format is a small, fully documented container: a magic, a version, a
length prefixed Python literal describing the array, and the raw data.
"""

from __future__ import annotations

#: The magic every .npy file starts with.
MAGIC = b"\x93NUMPY"

#: Versions we understand.
VERSIONS = ((1, 0), (2, 0), (3, 0))

#: The version we write.
WRITE_VERSION = (1, 0)

#: Data starts at a multiple of this many bytes.
ALIGNMENT = 64
