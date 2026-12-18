"""Constants of the CSV/TSV table format used by spectra-io.

The table format is the lingua franca of the project: every reader can be
converted into it and every writer can be converted from it.
"""

from __future__ import annotations

#: File extensions handled by this plugin.
EXTENSIONS = (".csv", ".tsv", ".txt")

#: Column names recognised as the X axis.
X_COLUMN_NAMES = ("x", "wavenumber", "wavenumbers", "wavelength", "nm", "x_value", "xvalues")

#: Column names recognised as a Y series.
Y_COLUMN_NAMES = ("y", "intensity", "absorbance", "transmittance", "counts", "signal")

#: Delimiters tried when reading, in order.
DELIMITERS = (",", "\t", ";", " ")
