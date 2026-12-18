"""Constants of the Varian / Agilent Cary ``.DSW`` and ``.BSW`` formats.

The layout is a Pascal-string magic followed by a fixed global header and one
or more spectral blocks. Each block is preceded by a 256 byte text metadata
area and holds consecutive little-endian float32 ``(wavelength, absorbance)``
pairs.

Sources: the public parseuv format notes (MIT-licensed text, behaviour only)
and independent inspection of synthetic files built from those facts.
"""

from __future__ import annotations

#: Pascal string at offset 0: length byte 0x11 then the ASCII product name.
MAGIC_LENGTH = 0x11
MAGIC_TEXT = b"Varian UV-VIS-NIR"
MAGIC = bytes([MAGIC_LENGTH]) + MAGIC_TEXT

#: Legacy global header. ``0x5D`` is the end wavelength, ``0x61`` the start
#: wavelength and ``0x6D`` the declared point count, all little-endian.
GLOBAL_END_OFFSET = 0x5D
GLOBAL_START_OFFSET = 0x61
GLOBAL_POINTS_OFFSET = 0x6D

#: Every spectral block is preceded by this many bytes of ASCII metadata.
METADATA_SIZE = 256

#: A spectral block shorter than this is treated as noise, not a scan.
MIN_POINTS = 30

#: Plausible UV-Vis-NIR bounds and step limits used while locating blocks.
WAVELENGTH_MIN = 190.0
WAVELENGTH_MAX = 1100.0
STEP_MIN = 0.001
STEP_MAX = 30.0
ABSORBANCE_MIN = -10.0
ABSORBANCE_MAX = 1000.0

#: The value pairs are little-endian IEEE float32.
PAIR_DTYPE = "<f4"

#: Offset of the printable title inside the metadata block.
TITLE_LENGTH = 128

#: Text metadata keys worth extracting into Dataset.metadata.
META_KEY_PATTERN = r"^([A-Za-z][A-Za-z0-9 /()._-]{1,48}):\s*(.+)$"
