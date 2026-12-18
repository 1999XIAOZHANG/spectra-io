"""Constants for mzML documents (MS1 spectra only)."""

from __future__ import annotations

#: Extensions handled by the plugin. ``.mzMLb`` is an HDF5 container and is
#: deliberately out of scope, so only the XML extension is declared.
EXTENSIONS = (".mzml",)

#: Root element tokens of a plain and of an indexed mzML document.
ROOT_TOKENS = (b"<mzML", b"<indexedmzML")

#: Controlled-vocabulary accessions used by the reader.
CV_MS_LEVEL = "MS:1000511"
CV_MZ_ARRAY = "MS:1000514"
CV_INTENSITY_ARRAY = "MS:1000515"
CV_FLOAT32 = "MS:1000521"
CV_FLOAT64 = "MS:1000523"
CV_ZLIB = "MS:1000574"
CV_NO_COMPRESSION = "MS:1000576"
CV_CENTROID = "MS:1000127"
CV_PROFILE = "MS:1000128"
CV_SCAN_START_TIME = "MS:1000016"

#: Units of the scan start time, as written in ``unitName`` or ``unitAccession``.
SCAN_TIME_MINUTE_UNITS = ("minute", "minutes", "UO:0000031")
SCAN_TIME_SECOND_UNITS = ("second", "seconds", "UO:0000010")

#: Only the first MS level is converted into a spectrum.
SUPPORTED_MS_LEVEL = 1

#: Axis unit and label of an m/z axis, and the intensity column label.
X_UNIT = "m/z"
X_LABEL = "m/z"
Y_LABEL = "intensity"

#: Array sizes in bytes, used to pick a dtype when no cvParam declares it.
PRECISION_BYTES = {32: 4, 64: 8}
