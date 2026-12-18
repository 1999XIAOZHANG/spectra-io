"""Constants for the TriVista .tvf XML format."""

from __future__ import annotations

#: Extensions handled by the plugin.
EXTENSIONS = (".tvf",)

#: Tokens that identify a VistaControl .tvf document in its head.
ROOT_TOKEN = b"<XmlMain"
AXIS_TOKEN = b"<xDim"

#: Separator used inside a ``ValueArray`` attribute and inside a frame body.
VALUE_ARRAY_SEPARATOR = "|"
FRAME_SEPARATOR = ";"

#: Axis units as spelled by VistaControl, mapped to the spectra-io unit code.
AXIS_UNITS = {
    "Nanometer": "nm",
    "nanometer": "nm",
    "nm": "nm",
    "Wavenumber": "cm-1",
    "wavenumber": "cm-1",
    "Wavenumber (cm-1)": "cm-1",
    "RamanShift": "cm-1",
    "Raman Shift": "cm-1",
    "cm-1": "cm-1",
    "ElectronVolt": "eV",
    "eV": "eV",
    "Second": "s",
    "s": "s",
}

#: Axis labels as spelled by the file, mapped to a readable label.
AXIS_LABELS = {
    "Nanometer": "wavelength",
    "Wavenumber": "wavenumber",
    "RamanShift": "raman shift",
    "Raman Shift": "raman shift",
    "ElectronVolt": "energy",
}

#: InfoSerialized groups that are flattened into typed metadata.
INFO_DETECTOR_GROUP = "Detector"
INFO_CALIBRATION_GROUP = "Calibration"
INFO_EXPERIMENT_GROUP = "Experiment"

#: Detector fields promoted to top-level metadata.
DETECTOR_FIELDS = {
    "No_of_Frames": "frames",
    "No_of_Accumulations": "accumulations",
    "Detector_Temperature": "temperature_c",
    "Exposure_Time_(ms)": "exposure_ms",
    "Calc_Average": "average",
}

#: Calibration fields promoted to top-level metadata.
CALIBRATION_FIELDS = {
    "Laser_Wavelength": "laser_wavelength_nm",
    "Central_Wavelength": "central_wavelength_nm",
}
