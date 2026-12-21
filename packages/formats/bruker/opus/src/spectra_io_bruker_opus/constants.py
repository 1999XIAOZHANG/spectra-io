"""Constants of the Bruker OPUS format.

Facts in this file were established by reading the published structure of OPUS
files (see docs/formats/bruker/opus.md and docs/provenance.md). No third-party code
was copied.
"""

from __future__ import annotations

from dataclasses import dataclass

#: Every OPUS file starts with these four bytes.
MAGIC = b"\x0a\x0a\xfe\xfe"

#: Length of the fixed file header, in bytes.
HEADER_SIZE = 24

#: Length of one directory entry, in bytes.
DIRECTORY_ENTRY_SIZE = 12

#: Directory entry field offsets, relative to the entry start.
ENTRY_TYPE_OFFSET = 0
ENTRY_SIZE_WORDS_OFFSET = 4
ENTRY_START_OFFSET = 8

#: Parameter entry layout inside a parameter block.
PARAM_KEY_SIZE = 3
PARAM_HEADER_SIZE = 8
PARAM_END_KEY = "END"

#: Parameter value type codes.
PARAM_TYPE_INT32 = 0
PARAM_TYPE_FLOAT64 = 1
PARAM_TYPE_STRING = 2

#: X unit codes found in the DXU parameter.
X_UNITS = {
    "WN": "cm-1",
    "MI": "um",
    "LGW": "ln(cm-1)",
    "PNT": "points",
}

#: Block type position 2: what kind of block this is.
CODE_2 = {
    0: "data",
    1: "data-parameters",
    2: "instrument-parameters",
    3: "acquisition-parameters",
    4: "fourier-transform-parameters",
    5: "plot-parameters",
    6: "optical-parameters",
    7: "gc-parameters",
    8: "library-search-parameters",
    9: "communication-parameters",
    10: "sample-origin-parameters",
    11: "lab-process-parameters",
}

#: Block type position 3: the physical quantity stored in a data block.
CODE_3 = {
    1: "spectrum",
    2: "interferogram",
    3: "phase",
    4: "absorbance",
    5: "transmittance",
    6: "kubelka-munk",
    10: "raman",
    12: "reflectance",
    13: "directory",
    14: "power",
    16: "atr",
    17: "photoacoustic",
}

#: Block type position 1: which beam a block belongs to.
CODE_1 = {
    1: "sample",
    2: "reference",
    3: "ratioed",
}

#: Block type position 5: extra payload layout.
CODE_5 = {
    2: "data-series",
    4: "compact",
    5: "history",
}

#: Human readable labels for the parameter keys we understand.
PARAM_LABELS = {
    "NPT": "Number of Data Points",
    "DPF": "Data Point Format",
    "FXV": "First X Value",
    "LXV": "Last X Value",
    "CSF": "Y Scaling Factor",
    "MNY": "Minimum Y Value",
    "MXY": "Maximum Y Value",
    "DXU": "X Units",
    "DAT": "Acquisition Date",
    "TIM": "Acquisition Time",
    "HFL": "Highest Fold Limit",
    "LFL": "Lowest Fold Limit",
    "ABP": "Absolute Peak Position",
    "RSN": "Run Sample Number",
    "SNM": "Sample Name",
    "CNM": "Compound Name",
    "EXP": "Experiment Name",
    "SFM": "Sample From",
    "INS": "Instrument Name",
    "VSN": "Version",
    "BMS": "Beam Splitter",
    "SRC": "Source",
    "DTC": "Detector",
    "APT": "Aperture",
    "VEL": "Scanner Velocity",
    "RES": "Resolution",
    "NSS": "Number of Scans",
    "HFQ": "Highest Frequency",
    "LFQ": "Lowest Frequency",
    "PHR": "Phase Resolution",
    "SPZ": "Sample Space",
    "ZFF": "Zerofilling Factor",
    "APR": "Apodization",
    "ACC": "Accumulation",
    "UID": "Unique Identifier",
}


@dataclass(frozen=True)
class BlockType:
    """The six bit fields packed into an OPUS block type code."""

    pos0: int = 0
    pos1: int = 0
    pos2: int = 0
    pos3: int = 0
    pos4: int = 0
    pos5: int = 0

    @property
    def is_directory(self) -> bool:
        return self.pos3 == 13

    @property
    def is_compact(self) -> bool:
        """A compact data block, whose payload layout is not implemented."""
        return self.pos2 == 0 and self.pos5 == 4 and not self.is_directory

    @property
    def is_data(self) -> bool:
        return (
            self.pos2 == 0
            and not self.is_directory
            and not self.is_compact
            and self.pos5 not in (2, 5)
        )

    @property
    def is_data_status(self) -> bool:
        return self.pos2 == 1

    @property
    def is_history(self) -> bool:
        return self.pos5 == 5

    @property
    def kind(self) -> str:
        """A short human readable name for this block."""
        if self.is_directory:
            return "directory"
        if self.is_history:
            return "history"
        if self.pos2 == 0:
            return CODE_3.get(self.pos3, f"data-{self.pos3}")
        return CODE_2.get(self.pos2, f"parameters-{self.pos2}")


def encode_type(
    pos0: int = 0, pos1: int = 0, pos2: int = 0, pos3: int = 0, pos4: int = 0, pos5: int = 0
) -> int:
    """Pack the six bit fields back into a 32 bit block type code."""
    return (
        (pos0 & 0x3)
        | ((pos1 & 0x3) << 2)
        | ((pos2 & 0x3F) << 4)
        | ((pos3 & 0x7F) << 10)
        | ((pos4 & 0x3) << 17)
        | ((pos5 & 0x7) << 19)
    )


def decode_type(type_int: int) -> BlockType:
    """Unpack a 32 bit block type code into its six bit fields."""
    return BlockType(
        pos0=type_int & 0x3,
        pos1=(type_int >> 2) & 0x3,
        pos2=(type_int >> 4) & 0x3F,
        pos3=(type_int >> 10) & 0x7F,
        pos4=(type_int >> 17) & 0x3,
        pos5=(type_int >> 19) & 0x7,
    )
