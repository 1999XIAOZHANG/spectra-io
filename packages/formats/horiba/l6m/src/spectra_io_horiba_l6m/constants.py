"""Constants of the Horiba LabSpec 6 ``.l6m`` binary container.

The container is a tag stream: every payload is preceded by a type tag that
names it (``Spectr``, ``Intens``, ``X``, ``Y``), a unit tag and a count tag.
This file is the single source of truth for those byte patterns. See
docs/formats/horiba/l6m.md for the evidence and its confidence level.
"""

from __future__ import annotations

#: File extensions handled by this plugin.
EXTENSIONS = (".l6m",)

#: The format signature the container starts with.
MAGIC = (b"LabSpec6",)

#: Type tag that precedes a labelled payload.
TYPE_TAG = b"typm\x01\x00\x00\x00"

#: Unit tag; a NUL terminated unit string follows it.
UNIT_TAG = b"uni\x7c\x01\x00\x00\x00"

#: Count tag; the float32 value count sits 12 bytes after its start.
COUNT_TAG = bytes.fromhex("dbd46c7d")
COUNT_OFFSET = 12

#: Data tag; the float32 payload starts 16 bytes after its start.
DATA_TAG = bytes.fromhex("e374616d")
DATA_OFFSET = 16

#: Search windows used to associate the tags of one payload.
UNIT_WINDOW = 96
CONTEXT_BEFORE = 128
CONTEXT_AFTER = 256

#: Upper bound on a plausible value count.
MAX_VALUES = 10_000_000

#: Payload labels.
LABEL_SPECTRAL_AXIS = "Spectr"
LABEL_INTENSITY = "Intens"
LABEL_SPATIAL_X = "X"
LABEL_SPATIAL_Y = "Y"

#: Spatial axes are short; anything larger is not a map axis.
MAX_SPATIAL_POINTS = 10_000

#: Unit strings mapped to our vocabulary.
UNIT_ALIASES = {
    "cm-1": "cm-1",
    "cm^-1": "cm-1",
    "cm⁻¹": "cm-1",
    "1/cm": "cm-1",
    "nm": "nm",
    "ev": "eV",
}

#: Warning emitted on every read, because only one map layout is validated.
EXPERIMENTAL_WARNING = "horiba_labspec6_binary_experimental"
