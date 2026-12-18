"""Constants of the Ocean Optics / OceanView ``.ProcSpec`` archive.

This file is the single source of truth for the structure. See
docs/formats/ocean-optics/procspec.md for the evidence behind every rule.

The file is a plain ZIP archive; the ZIP signature is a container fact and is
never declared as a format magic. The plugin detector combines it with the
member names OceanView writes.
"""

from __future__ import annotations

#: File extensions handled by this plugin.
EXTENSIONS = (".procspec",)

#: ZIP local file header and end-of-central-directory signatures (container).
ZIP_LOCAL_HEADER = b"PK\x03\x04"
ZIP_EMPTY_HEADER = b"PK\x05\x06"

#: The spectral arrays live in one member called ``ps_<name>.xml``.
SPECTRUM_MEMBER_PREFIX = "ps_"
SPECTRUM_MEMBER_SUFFIX = ".xml"

#: Fixed members OceanView adds next to the spectrum.
VERSION_MEMBER = "OOIVersion.txt"
SIGNATURE_MEMBER = "OOISignatures.xml"

#: XML tags that carry the arrays.
TAG_WAVELENGTHS = "channelWavelengths"
TAG_PROCESSED = "processedPixels"
TAG_PIXEL_VALUES = "pixelValues"

#: Parent tags that give a ``pixelValues`` block its role.
PARENT_SAMPLE = "sourceSpectra"
PARENT_DARK = "darkSpectrum"
PARENT_REFERENCE = "referenceSpectrum"

#: Core processor hints in the XML that type the processed array.
PROCESSED_HINTS = (
    ("transmissioncoreprocessor", "transmittance"),
    ("transmissionintensitydescriptor", "transmittance"),
    ("reflectioncoreprocessor", "reflectance"),
    ("reflectionintensitydescriptor", "reflectance"),
    ("absorbancecoreprocessor", "absorbance"),
    ("absorbanceintensitydescriptor", "absorbance"),
)

#: Acquisition tags copied into metadata when present.
METADATA_TAGS = (
    "integrationTime",
    "boxcarWidth",
    "scansToAverage",
    "spectrometerSerialNumber",
    "serialNumber",
    "spectrometerClass",
    "numberOfPixels",
    "timestamp",
)

#: Supported hash algorithm of the optional signature member.
SIGNATURE_ALGORITHMS = ("sha-512", "sha512", "sha2-512")

#: Unit of the processed signal.
PROCESSED_UNITS = {"transmittance": "%", "reflectance": "%", "absorbance": "AU"}
