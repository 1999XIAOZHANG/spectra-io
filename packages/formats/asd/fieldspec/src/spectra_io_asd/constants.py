"""Constants for ASD FieldSpec binary files."""

from __future__ import annotations

#: Extensions handled by the plugin.
EXTENSIONS = (".asd", ".ASD")

#: Every supported revision starts with one of these three byte tags.
MAGIC = (b"ASD", b"as2", b"as3", b"as4", b"as5", b"as6", b"as7", b"as8")

#: Common ASD metadata block, starting at byte 3. Its size is 481 bytes, so the
#: target spectrum starts at byte 484.
HEADER_FORMAT = (
    "<157s 18s B B b b l b l f f b b b b b H 128s 56s L h h H H f f f f "
    "h b 4b H H H b L H H H H f f 27s 5b"
)
HEADER_OFFSET = 3
SPECTRUM_OFFSET = 484

DATA_FORMATS = {0: "<f4", 1: "<i4", 2: "<f8", 3: "<f8"}

DATA_TYPES = {
    0: "raw",
    1: "reflectance",
    2: "radiance",
    3: "no_units",
    4: "irradiance",
    5: "quality_index",
    6: "transmittance",
    7: "unknown",
    8: "absorbance",
}

INSTRUMENTS = {
    0: "unknown",
    1: "PSII",
    2: "LabSpec VNIR",
    3: "FieldSpec VNIR",
    4: "FieldSpec FR",
    5: "FieldSpec NIR",
    6: "CHEM",
    7: "LabSpec Pro",
    10: "HandHeld",
}

CALIBRATION_TYPES = {
    0: "absolute",
    1: "base",
    2: "lamp",
    3: "fiber_optic",
    4: "unknown",
}

#: Classifier metadata fields preceding the constituent count.
CLASSIFIER_FIELDS = 21
