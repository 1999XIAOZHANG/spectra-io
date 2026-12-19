"""Constants and provenance of the NeXus NXentry / NXdata layout.

This file is the single source of truth for the structure this plugin relies
on. NeXus is an HDF5 application standard, not a byte layout: the stable read
contract is the ``NXdata`` group with its ``@signal``, ``@axes`` and ``@units``
attributes. ``entry/definition`` names an application definition (``NXxas``,
``NXmpes``, ``NXxps``, ...) and is metadata only; this reader has no branch per
definition.

See docs/formats/standards/nexus.md for the full table and confidence notes.
"""

from __future__ import annotations

#: Suffixes the plugin handles. ``.nxs`` is the explicit NeXus suffix; ``.h5``
#: and ``.hdf5`` are shared with the generic HDF5 container.
EXTENSIONS = (".nxs", ".h5", ".hdf5")

#: The HDF5 superblock signature. It is a container fact, not a NeXus magic:
#: every NeXus file is an HDF5 file, but most HDF5 files are not NeXus.
HDF5_SIGNATURE = b"\x89HDF\r\n\x1a\n"

#: Offsets where the superblock can start: byte 0 or 512 (HDF5 user block).
SIGNATURE_OFFSETS = (0, 512)

#: The HDF5 group attribute that carries the NeXus class name.
NX_CLASS = "NX_class"

#: Group classes this reader looks for.
NX_ENTRY = "NXentry"
NX_DATA = "NXdata"

#: ``NXdata`` attributes.
SIGNAL_ATTRIBUTE = "signal"
AXES_ATTRIBUTE = "axes"
UNITS_ATTRIBUTE = "units"
INDICES_ATTRIBUTE = "indices"

#: Older NeXus files mark the signal dataset with ``signal=1`` instead of using
#: the group-level ``@signal`` attribute.
SIGNAL_FLAG_VALUES = (1, "1", True, b"1", b"true", "true")

#: ``entry/definition`` dataset name.
DEFINITION_DATASET = "definition"

#: Optional entry groups copied into metadata when present.
INSTRUMENT_GROUP = "instrument"
SOURCE_GROUP = "source"
MONOCHROMATOR_GROUP = "monochromator"

#: Optional ``instrument`` / ``source`` dataset read into metadata.
NAME_DATASET = "name"
TYPE_DATASET = "type"

#: A ``@axes`` entry of ``"."`` means "use the array index for this dimension".
INDEX_AXIS = "."

#: Dimension names used by the data model.
AXIS_DIM = "x"
SERIES_DIM = "series"
INDEX_LABEL = "index"
SERIES_LABEL = "series"

#: Metadata prefix.
META = "nexus."

#: The optional extra that installs h5py.
EXTRA = "hdf5"

#: The third party package the extra installs.
DEPENDENCY_PACKAGE = "h5py"

#: Hint appended to MissingExtraError messages.
DEPENDENCY_HINT = "install spectra-io-nexus[hdf5] (h5py>=3.8)"

#: One dataset is read at once, because NeXus defines no chunking convention
#: for spectral data. Refuse a larger signal instead of risking an OOM.
MAX_DATASET_BYTES = 512 * 1024 * 1024

#: The detector only receives the first 4 KiB of a file (core HEAD_BYTES), so
#: it can look at the structural marker strings but cannot walk the HDF5 tree.
#: These are a pre-filter; the reader does the authoritative NX_class walk.
MARKER_NX_CLASS = b"NX_class"
MARKER_NX_ENTRY = b"NXentry"
DETECTOR_MARKERS = (MARKER_NX_CLASS, MARKER_NX_ENTRY)

#: Every fact the reader relies on, with its source and confidence.
#:
#: ``spec`` means the NeXus standard states it. ``verified`` means a synthetic
#: file built from these facts plus a test confirms the reader path.
SOURCES = {
    "nexus-standard": {
        "url": "https://manual.nexusformat.org/",
        "ref": "NeXus manual / NXDL application definitions",
        "license": "public standard and public documentation",
        "track": "spec fact",
        "read_on": "2026-12-19",
        "note": (
            "NXentry contains one or more NXdata groups; NXdata carries @signal, "
            "@axes and @units; entry/definition names the application definition"
        ),
    },
    "h5py": {
        "url": "https://www.h5py.org/",
        "ref": "h5py >= 3.8 (runtime dependency, [hdf5] extra)",
        "license": "BSD-3-Clause",
        "track": "dependency",
        "read_on": "2026-12-19",
        "note": "used to open HDF5 files and read groups, datasets and attributes",
    },
    "pynxtools": {
        "url": "https://github.com/FAIRmat-NFDI/pynxtools",
        "ref": "Apache-2.0 reference implementation (read for structure only)",
        "license": "Apache-2.0",
        "track": "A (facts only; not imported)",
        "read_on": "2026-12-19",
        "note": (
            "confirms that NXdata @signal/@axes/@units is the generic read entry "
            "and that application definitions are conventions, not file layouts"
        ),
    },
}

#: Assertion-level facts. ``confidence`` follows docs/provenance.md.
FACTS = (
    {
        "fact": "A NeXus file is an HDF5 file whose root holds at least one NXentry group",
        "source": "nexus-standard",
        "confidence": "spec",
    },
    {
        "fact": "An NXentry group holds at least one NXdata group with @signal, @axes and @units",
        "source": "nexus-standard",
        "confidence": "spec",
    },
    {
        "fact": "@axes lists one entry per signal dimension; '.' means use the array index",
        "source": "nexus-standard",
        "confidence": "spec",
    },
    {
        "fact": (
            "entry/definition names an application definition "
            "(NXxas, NXmpes, NXxps, ...) and does not change the NXdata layout"
        ),
        "source": "nexus-standard",
        "confidence": "spec",
    },
    {
        "fact": (
            "NeXus axes may be descending (for example binding energy); "
            "the data model requires an ascending axis"
        ),
        "source": "nexus-standard",
        "confidence": "verified",
    },
    {
        "fact": (
            "A signal dataset can carry an older signal=1 flag "
            "instead of the NXdata @signal attribute"
        ),
        "source": "nexus-standard",
        "confidence": "reported",
    },
    {
        "fact": "HDF5 superblock signature is 89 48 44 46 0d 0a 1a 0a at offset 0 or 512",
        "source": "h5py",
        "confidence": "spec",
    },
    {
        "fact": (
            "The detector sees only the first 4 KiB, so NX_class/NXentry markers "
            "are a pre-filter, not a full tree walk"
        ),
        "source": "nexus-standard",
        "confidence": "verified",
    },
)

__all__ = [name for name in dir() if not name.startswith("_")]
