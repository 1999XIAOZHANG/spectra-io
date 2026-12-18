"""Constants for BUCHI NIRCal .nir files."""

from __future__ import annotations

#: Extension handled by the plugin.
EXTENSIONS = (".nir",)

#: NIRCal files start with a human readable project header.
MAGIC = (b"NIRCAL Project File",)

#: Marker that introduces one spectrum data segment.
BEGIN_MARKER = b"\nbegin\n"
END_MARKER = b"\nend\n"

#: Marker repeated once per spectrum info block (plus one global marker).
SPECTRUM_INFO_MARKER = b"\n38/{"

#: Text marker for the number of spectral values.
VALUES_RE = rb"(\d+)\s+Values"

#: Wavenumber lines look like ``1/4000.0``.
WAVENUMBER_RE = rb"(?m)^\s*\d+\s*/\s*([-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)\s*$"
