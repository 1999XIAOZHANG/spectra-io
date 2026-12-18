"""spectra-io: vendor-agnostic I/O for spectroscopy and instrument data.

The core package knows nothing about any specific vendor format. Formats live in
separate plugin packages that register themselves through the "spectra_io.formats"
entry-point group.
"""

from .api import convert, default_registry, list_formats, read_dataset, write_dataset
from .errors import (
    FormatError,
    PluginError,
    SpectraIOError,
    UnknownFormatError,
    WriteNotSupportedError,
)
from .model import Axis, Dataset, Metadata, Provenance
from .ole import CompoundFile
from .registry import ENTRY_POINT_GROUP, PLUGIN_API_VERSION, FormatPlugin, Registry

__all__ = [
    "Axis",
    "CompoundFile",
    "Dataset",
    "ENTRY_POINT_GROUP",
    "FormatError",
    "FormatPlugin",
    "Metadata",
    "PLUGIN_API_VERSION",
    "PluginError",
    "Provenance",
    "Registry",
    "SpectraIOError",
    "UnknownFormatError",
    "WriteNotSupportedError",
    "convert",
    "default_registry",
    "list_formats",
    "read_dataset",
    "write_dataset",
]

__version__ = "0.0.1"
