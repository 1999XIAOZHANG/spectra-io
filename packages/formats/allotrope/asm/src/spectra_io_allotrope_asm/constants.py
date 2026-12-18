"""Constants for the Allotrope Simple Model (ASM) JSON writer."""

from __future__ import annotations

#: Extensions handled by the writer. ``.asm.json`` is the primary extension;
#: ``.json`` is declared so a plain suffix still reaches this writer, and an
#: explicit ``format="allotrope-asm"`` covers every other file name.
EXTENSIONS = (".asm.json", ".json")

#: Official manifest of the technique the writer emits (spectrophotometry).
#: Only field names and this public URL are used; no schema text is copied.
MANIFEST_URL = (
    "https://purl.allotrope.org/manifests/spectrophotometry/REC/2024/09/spectrophotometry.manifest"
)

#: Technique field level, as required by the ASM envelope.
TECHNIQUE = "spectrophotometry"

#: ASM vocabulary keys used by the writer.
KEY_MANIFEST = "$asm.manifest"
KEY_TFL = "$asm.tfl"
KEY_AGGREGATE_DOCUMENT = "spectrophotometry aggregate document"
KEY_MEASUREMENT_AGGREGATE = "measurement aggregate document"
KEY_MEASUREMENT = "measurement document"
KEY_DATA_SYSTEM = "data system document"
KEY_SAMPLE = "sample document"
KEY_DEVICE = "device system document"
KEY_DATA_CUBE = "spectrum data cube"

#: The experiment type reported for a single spectrum.
EXPERIMENT_TYPE = "Spectrum"

#: Who converted the file.
CONVERTER_NAME = "spectra-io"

#: Fallback when the dataset carries no unit.
DEFAULT_UNIT = "arbitrary unit"

#: Fallback measure and dimension names.
DEFAULT_MEASURE_NAME = "value"
DEFAULT_DIMENSION_NAME = "x"
