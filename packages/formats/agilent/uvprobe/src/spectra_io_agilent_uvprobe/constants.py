"""Constants of the Agilent UV-Probe .kin format.

A .kin file is an OLE2 compound document. Each measurement lives in a storage
path that encodes the storage number, the data set number and the block kind.
"""

from __future__ import annotations

#: The path of the spectrum blocks inside a data set.
SPECTRUM_PREFIX = "DataSpectrumStorage/Data/"

#: Stream names inside the spectrum block.
STREAM_X = "X Data.1"
STREAM_Y = "Y Data.1"
STREAM_HEADER = "Data Header.1"

#: Stream names that carry the metadata of a data set.
STREAM_HEADER_INFO = "DataSetHeaderInfo"
STREAM_HISTORY = "DataSetHistory"

#: The measuring mode codes of the data header.
MEASURING_MODES = {
    1: ("transmittance", "%"),
    2: ("absorbance", ""),
    4: ("reflectance", "%"),
}

#: The X axis of a UV-Probe spectrum is a wavelength in nanometres.
X_UNIT = "nm"
