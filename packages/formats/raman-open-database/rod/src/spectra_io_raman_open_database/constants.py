"""Constants for the Raman Open Database (ROD) text files."""

from __future__ import annotations

#: Extensions handled by the plugin. ROD serves both ``.rod`` downloads and
#: ``.txt`` copies, and ``.rod`` is declared first because it is unambiguous.
EXTENSIONS = (".rod", ".txt")

#: CIF header prefix of a ROD download. CIF 2.0 is what ROD publishes today;
#: older 1.1 files parse with the same tokenizer.
CIF_MAGIC = "#\\#CIF"

#: Tags that prove the CIF file carries a Raman measurement, not just a
#: crystal structure. Any one of them is enough.
ROD_TAGS = (b"_raman_", b"_rod_database", b"_raman_spectrum")

#: The two columns of the spectrum loop, in canonical order.
SPECTRUM_X_TAG = "_raman_spectrum.raman_shift"
SPECTRUM_Y_TAG = "_raman_spectrum.intensity"

#: ROD does not declare a unit for the shift; the community value is cm-1.
X_UNIT = "cm-1"

#: Column names kept from the CIF header, mapped to metadata keys.
METADATA_TAGS = {
    "_rod_database.code": "rod.code",
    "_chemical_name_mineral": "sample.mineral",
    "_chemical_name_systematic": "sample.name",
    "_chemical_formula_sum": "sample.formula",
    "_chemical_formula_structural": "sample.formula_structural",
    "_raman_determination_method": "rod.determination_method",
    "_raman_measurement_device.company": "rod.device.company",
    "_raman_measurement_device.model": "rod.device.model",
    "_raman_measurement_device.excitation_laser_type": "rod.laser.type",
    "_raman_measurement_device.excitation_laser_wavelength": "rod.laser_wavelength_nm",
    "_raman_measurement_device.diffraction_grating": "rod.device.grating",
    "_raman_measurement_device.resolution": "rod.device.resolution",
    "_raman_measurement.range_min": "rod.range_min",
    "_raman_measurement.range_max": "rod.range_max",
    "_raman_measurement.integration_time": "rod.integration_time_s",
    "_raman_measurement.temperature": "rod.temperature_k",
    "_raman_measurement.pressure": "rod.pressure",
    "_raman_measurement.background_subtraction": "rod.background_subtraction",
    "_raman_measurement.baseline_correction": "rod.baseline_correction",
}

#: Tags that hold a number even though the CIF value is a string token.
NUMERIC_TAGS = frozenset(
    {
        "_raman_measurement_device.excitation_laser_wavelength",
        "_raman_measurement_device.resolution",
        "_raman_measurement.range_min",
        "_raman_measurement.range_max",
        "_raman_measurement.integration_time",
        "_raman_measurement.temperature",
        "_raman_measurement.pressure",
        "_raman_measurement_device.diffraction_grating",
    }
)

#: CIF reserved words that end a loop or a value list.
KEYWORDS = frozenset({"loop_", "stop_", "global_", "save_"})
