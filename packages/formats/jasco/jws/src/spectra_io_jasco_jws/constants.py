"""Constants of the JASCO .jws format.

A .jws file is an OLE2 compound document (Microsoft Compound File) holding one
stream per data set.
"""

from __future__ import annotations

#: The OLE2 compound document signature.
OLE_MAGIC = bytes.fromhex("d0cf11e0a1b11ae1")

#: The stream holding the data set description.
STREAM_DATA_INFO = "DataInfo"

#: The stream holding the measured values.
STREAM_Y_DATA = "Y-Data"

#: The stream holding the instrument path.
STREAM_BASE_INFO = "BaseInfo"

#: Optional streams that describe the measurement.
INFO_HINTS = ("ModuleInfo", "SampleInfo", "UserInfo", "MeasParam")

#: Field offsets inside the DataInfo stream (little endian).
DATA_INFO_CHANNELS = 12
DATA_INFO_POINTS = 20
DATA_INFO_FIRST_X = 24
DATA_INFO_LAST_X = 32

#: The path length inside BaseInfo is a big endian 16 bit number.
BASE_INFO_PATH_LENGTH = 20
BASE_INFO_PATH = 24

#: Heuristic used to guess the X unit from the axis range.
NM_MIN = 150.0
NM_MAX = 2500.0
