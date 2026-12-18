"""Constants of the Shimadzu UVProbe native ``.spc`` spectra.

Two layouts share the extension:

* the UVProbe OLE2 compound document, whose streams hold the X and Y arrays;
* the instrument "flat" record, a 0x78 byte header followed by float32 values.

This file is the single source of truth for both. See
docs/formats/shimadzu/native.md for the evidence behind every field.
"""

from __future__ import annotations

#: File extensions handled by this plugin.
EXTENSIONS = (".spc",)

#: The OLE2 container signature lives in spectra_io.probe as a container fact;
#: it is never declared as a format magic here.

#: OLE2 storage pattern of one data set: DataStorage<K>/DataSetGroup/DataSet<J>/
STORAGE_PATTERN = r"DataStorage(\d+)/DataSetGroup/DataSet(\d+)/"

#: Stream leaf names inside a data set.
STREAM_X = "X Data.1"
STREAM_Y = "Y Data.1"
STREAM_HEADER = "Data Header.1"
STREAM_HEADER_INFO = "DataSetHeaderInfo"

#: ``Data Header.1`` holds the point count and the measuring mode.
HEADER_POINT_OFFSET = 0
HEADER_MODE_OFFSET = 4

#: Measuring mode word of the OLE2 layout.
OLE2_MODES = {
    1: "transmittance",
    2: "absorbance",
    4: "reflectance",
}

#: Shift between the OLE automation date and the Unix epoch.
OLE_AUTOMATION_EPOCH_DAYS = 25569

#: The flat record starts with a 0x78 byte header.
FLAT_HEADER_BYTES = 0x78

#: Flat header offsets.
FLAT_OFFSET_FAMILY = 0x00
FLAT_OFFSET_FIXED = 0x02
FLAT_OFFSET_MODE = 0x04
FLAT_OFFSET_SPEED = 0x06
FLAT_OFFSET_INTERVAL_CODE = 0x08
FLAT_OFFSET_X_HIGH = 0x0A
FLAT_OFFSET_X_LOW = 0x0E
FLAT_OFFSET_ORDINATE_MAX = 0x12
FLAT_OFFSET_ORDINATE_MIN = 0x16
FLAT_OFFSET_TIME = 0x64
FLAT_OFFSET_DATE = 0x6D
FLAT_OFFSET_POINTS = 0x76
FLAT_OFFSET_VALUES = 0x78
FLAT_TIME_BYTES = 9
FLAT_DATE_BYTES = 9

#: The second word of a flat header is always 2.
FLAT_FIXED_WORD = 2

#: Accepted scan speed codes.
FLAT_SPEED_CODES = (3, 5, 7)

#: Photometric code of the flat record; only 1 is understood as absorbance.
FLAT_MODES = {
    1: "absorbance",
}

#: Sampling interval codes when they are populated.
FLAT_INTERVAL_STEPS = {
    4: 0.5,
    5: 1.0,
    6: 2.0,
}

#: Default axis unit of a UV-Vis spectrum.
DEFAULT_X_UNIT = "nm"

#: The Galactic SPC version byte lives at offset 1; those files are not ours.
GALACTIC_VERSION_OFFSET = 1
GALACTIC_VERSION_BYTES = (0x4B, 0x4C, 0x4D)
