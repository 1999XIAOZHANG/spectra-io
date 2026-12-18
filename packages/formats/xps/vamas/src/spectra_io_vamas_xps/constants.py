"""Constants of the VAMAS / ISO 14976 surface-analysis text format.

VAMAS is a positional text format: every line is a bare value whose meaning is
fixed by the record that came before it. The record order below was derived
from the public description of the format and from independent readers; the
paid ISO 14976 text is not reproduced here and must not be copied into the
repository.

Only the record *slots* the reader actually needs are named. A complete block
has 40 numbered slots, and a file-level inclusion list decides which of them
are repeated in later blocks.
"""

from __future__ import annotations

#: Suffix claimed by this plugin. ``.npl`` is a related but different export
#: and is deliberately out of scope.
EXTENSIONS = (".vms",)

#: First line of every file. Detection is a prefix test, not equality, so a
#: trailing revision note does not break a file.
MARKER = "VAMAS Surface Chemical Analysis"

#: Experiment modes the reader understands. Modes outside this tuple are
#: rejected instead of guessed.
EXP_MODES = ("MAP", "MAPDP", "MAPSV", "MAPSVDP", "NORM", "SDP", "SDPSV", "SEM", "NOEXP")

#: Experiment modes whose header carries an extra "number of spectral regions"
#: record.
REGION_COUNT_MODES = ("MAP", "MAPDP", "NORM", "SDP")

#: Experiment modes whose header carries three map-size records.
MAP_MODES = ("MAP", "MAPDP")

#: Scan modes. MAPPING is recognised but rejected by the reader.
SCAN_REGULAR = "REGULAR"
SCAN_IRREGULAR = "IRREGULAR"
SCAN_MAPPING = "MAPPING"
SCAN_MODES = (SCAN_REGULAR, SCAN_IRREGULAR, SCAN_MAPPING)

#: Techniques named by the format. Anything else is reported as-is.
TECHNIQUES = (
    "AES diff",
    "AES dir",
    "EDX",
    "ELS",
    "FABMS",
    "FABMS energy spec",
    "ISS",
    "SIMS",
    "SIMS energy spec",
    "SNMS",
    "SNMS energy spec",
    "UPS",
    "XPS",
    "XRF",
)

#: Techniques whose blocks carry the three sputtering-ion records.
SPUTTER_TECHNIQUES = (
    "FABMS",
    "FABMS energy spec",
    "ISS",
    "SIMS",
    "SIMS energy spec",
    "SNMS",
    "SNMS energy spec",
)

#: Experiment modes whose blocks carry the three sputtering-ion records.
SPUTTER_MODES = ("MAPDP", "MAPSVDP", "SDP", "SDPSV")

#: Block slots, in file order. Slot 0 is the year; the last slot is the
#: additional-parameter list. The index is what the inclusion list refers to.
SLOT_YEAR = 0
SLOT_BLOCK_COMMENTS = 7
SLOT_TECHNIQUE = 8
SLOT_MAP_COORDINATES = 9
SLOT_EXPERIMENT_VARIABLES = 10
SLOT_SOURCE_LABEL = 11
SLOT_SPUTTER_ION = 12
SLOT_SOURCE_ENERGY = 13
SLOT_SOURCE_STRENGTH = 14
SLOT_SOURCE_BEAM_WIDTH = 15
SLOT_FIELD_OF_VIEW = 16
SLOT_LINESCAN = 17
SLOT_SOURCE_POLAR_ANGLE = 18
SLOT_SOURCE_AZIMUTH = 19
SLOT_ANALYSER_MODE = 20
SLOT_PASS_ENERGY = 21
SLOT_DIFFERENTIAL_WIDTH = 22
SLOT_MAGNIFICATION = 23
SLOT_WORK_FUNCTION = 24
SLOT_TARGET_BIAS = 25
SLOT_ANALYSIS_WIDTH = 26
SLOT_TAKE_OFF = 27
SLOT_SPECIES = 28
SLOT_TRANSITION = 29
SLOT_ABSCISSA = 30
SLOT_VARIABLES = 31
SLOT_SIGNAL_MODE = 32
SLOT_DWELL_TIME = 33
SLOT_SCANS = 34
SLOT_TIME_CORRECTION = 35
SLOT_SPUTTER_SOURCE = 36
SLOT_SAMPLE_TILT = 37
SLOT_SAMPLE_ROTATION = 38
SLOT_ADDITIONAL_PARAMETERS = 39

#: Number of numbered block slots.
BLOCK_SLOT_COUNT = 40

#: Default energy unit when the file leaves the abscissa unit empty.
DEFAULT_ENERGY_UNIT = "eV"

#: Confidence of the structural facts, mirrored in docs/provenance.md. The
#: ISO text is paywalled, so nothing here is marked ``spec``.
CONFIDENCE = "reported"
