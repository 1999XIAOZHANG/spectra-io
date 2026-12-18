"""Constants of the PP Systems UniSpec exports.

This file is the single source of truth for the layout. See
docs/formats/pp-systems/unispec.md for the evidence behind every rule.
"""

from __future__ import annotations

#: Extensions handled by this plugin.
EXTENSIONS = (".spt", ".spu")

#: Extension -> instrument variant.
VARIANTS = {".spt": "sc", ".spu": "dc"}

#: The default axis unit of a UniSpec export.
DEFAULT_AXIS_UNIT = "nm"

#: Preamble keys that mark a UniSpec export (lower case, with or without colon).
PREAMBLE_HINTS = ("unispec", "file", "date", "notes", "instrument")

#: Axis header fragments that mark the first column as the wavelength axis.
AXIS_HINTS = ("wave", "wl", "nm")

#: Column label fragments, checked in order.
REFLECTANCE_HINTS = ("reflect", "refl", "r%")
WHITE_HINTS = ("white", "ref")
TARGET_HINTS = ("target", "sample")
CHANNEL_HINTS = ("channel", "chan")

#: Signal names of the two variants, primary first.
SC_SIGNALS = ("reflectance", "dn_white", "dn_target")
DC_SIGNALS = ("reflectance", "channel_a_dn", "channel_b_dn")
