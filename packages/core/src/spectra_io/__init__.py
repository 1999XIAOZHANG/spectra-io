"""spectra-io: vendor-agnostic I/O for spectroscopy and instrument data.

The core package knows nothing about any specific vendor format. Formats live in
separate plugin packages that register themselves through the "spectra_io.formats"
entry-point group.
"""

from .api import convert, default_registry, list_formats, read_dataset, write_dataset
from .errors import (
    AmbiguousFormatError,
    FormatError,
    KnownButRejectedError,
    MissingDependencyError,
    MissingExtraError,
    PluginError,
    SpectraIOError,
    UnknownFormatError,
    WriteNotSupportedError,
)
from .model import (
    ROLE_BACKGROUND,
    ROLE_INTERFEROGRAM,
    ROLE_REFERENCE,
    ROLE_SAMPLE,
    ROLE_UNKNOWN,
    ROLES,
    Axis,
    Dataset,
    Metadata,
    Provenance,
    Signal,
)
from .ole import CompoundFile
from .probe import OLE2
from .registry import (
    ENTRY_POINT_GROUP,
    PLUGIN_API_VERSION,
    REJECTION_ENTRY_POINT_GROUP,
    FormatPlugin,
    FormatRejection,
    Registry,
)
from .sniff import (
    PRIORITY_CONTAINER,
    PRIORITY_EXTENSION_ONLY,
    PRIORITY_FORMAT_MAGIC,
    PRIORITY_GENERIC_DETECTOR,
    PRIORITY_VENDOR_DETECTOR,
    PRIORITY_WEAK_DETECTOR,
)

__all__ = [
    "AmbiguousFormatError",
    "Axis",
    "CompoundFile",
    "Dataset",
    "ENTRY_POINT_GROUP",
    "FormatError",
    "FormatPlugin",
    "FormatRejection",
    "KnownButRejectedError",
    "Metadata",
    "MissingDependencyError",
    "MissingExtraError",
    "OLE2",
    "PLUGIN_API_VERSION",
    "PRIORITY_CONTAINER",
    "PRIORITY_EXTENSION_ONLY",
    "PRIORITY_FORMAT_MAGIC",
    "PRIORITY_GENERIC_DETECTOR",
    "PRIORITY_VENDOR_DETECTOR",
    "PRIORITY_WEAK_DETECTOR",
    "PluginError",
    "Provenance",
    "REJECTION_ENTRY_POINT_GROUP",
    "ROLE_BACKGROUND",
    "ROLE_INTERFEROGRAM",
    "ROLE_REFERENCE",
    "ROLE_SAMPLE",
    "ROLE_UNKNOWN",
    "ROLES",
    "Registry",
    "Signal",
    "SpectraIOError",
    "UnknownFormatError",
    "WriteNotSupportedError",
    "convert",
    "default_registry",
    "list_formats",
    "read_dataset",
    "write_dataset",
]

__version__ = "1.0.0"
