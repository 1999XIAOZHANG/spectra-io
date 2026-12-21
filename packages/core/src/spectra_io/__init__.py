"""spectra-io: vendor-agnostic I/O for spectroscopy and instrument data.

The core package knows nothing about any specific vendor format. Formats live in
separate plugin packages that register themselves through the "spectra_io.formats"
entry-point group.
"""

from .api import convert, default_registry, list_formats, read_dataset, write_dataset
from .directory import DirectoryFacts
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
from .lazy import (
    LAZY_ACTIVE,
    LAZY_REASON,
    LAZY_REQUESTED,
    LazyArray,
    MemmapSpec,
    materialize,
    open_memmap,
)
from .model import (
    ROLE_BACKGROUND,
    ROLE_FID,
    ROLE_INTERFEROGRAM,
    ROLE_REFERENCE,
    ROLE_SAMPLE,
    ROLE_TIME_DOMAIN,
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
    SUPPORTED_PLUGIN_API_VERSIONS,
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
    "DirectoryFacts",
    "ENTRY_POINT_GROUP",
    "FormatError",
    "FormatPlugin",
    "FormatRejection",
    "KnownButRejectedError",
    "LAZY_ACTIVE",
    "LAZY_REASON",
    "LAZY_REQUESTED",
    "LazyArray",
    "Metadata",
    "MemmapSpec",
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
    "ROLE_FID",
    "ROLE_INTERFEROGRAM",
    "ROLE_REFERENCE",
    "ROLE_SAMPLE",
    "ROLE_TIME_DOMAIN",
    "ROLE_UNKNOWN",
    "ROLES",
    "Registry",
    "SUPPORTED_PLUGIN_API_VERSIONS",
    "__version__",
    "Signal",
    "SpectraIOError",
    "UnknownFormatError",
    "WriteNotSupportedError",
    "convert",
    "default_registry",
    "list_formats",
    "materialize",
    "open_memmap",
    "read_dataset",
    "write_dataset",
]

__version__ = "1.6.0"
