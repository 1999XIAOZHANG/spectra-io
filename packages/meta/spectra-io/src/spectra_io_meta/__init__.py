"""Marker module for the ``spectra-io`` meta distribution.

Installing ``spectra-io`` pulls in ``spectra-io-core``, the CLI and every format
plugin.  The import package is :mod:`spectra_io`, provided by
``spectra-io-core``; this distribution deliberately does not ship that package.
"""

__version__ = "1.5.0"

__all__ = ["__version__"]
