"""Deterministic Allotrope Simple Model (ASM) fixture generator.

The fixture is a canonical spectrophotometry document: the ASM envelope, one
measurement document with a sample, a device, and a spectrum data cube holding
one measure and one dimension array. Only public vocabulary field names are
used.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

#: Manifest of the technique the fixture describes.
MANIFEST_URL = (
    "https://purl.allotrope.org/manifests/spectrophotometry/REC/2024/09/spectrophotometry.manifest"
)

#: Wavelength sampling of the canonical spectrum, in nm.
WAVELENGTHS = tuple(round(400.0 + 10.0 * index, 1) for index in range(16))

#: Absorbance of the canonical spectrum: one Gaussian band at 470 nm.
ABSORBANCE = tuple(
    round(0.9 * math.exp(-(((value - 470.0) / 18.0) ** 2)), 6) for value in WAVELENGTHS
)


def build_asm_document() -> dict:
    """Build the canonical ASM document."""
    return {
        "$asm.manifest": MANIFEST_URL,
        "spectrophotometry aggregate document": {
            "$asm.tfl": "spectrophotometry",
            "measurement aggregate document": {
                "measurement document": [
                    {
                        "measurement identifier": "sample-1",
                        "measurement time": "2026-12-18T09:00:00Z",
                        "experiment type": "Spectrum",
                        "sample document": {"sample identifier": "SAMPLE-1"},
                        "device system document": {
                            "product manufacturer": "Agilent",
                            "model number": "Cary 60",
                            "equipment serial number": "MY12345678",
                        },
                        "spectrum data cube": {
                            "measures": [
                                {
                                    "name": "absorbance",
                                    "unit": "mAU",
                                    "values": list(ABSORBANCE),
                                }
                            ],
                            "dimensions": [
                                {
                                    "name": "wavelength",
                                    "unit": "nm",
                                    "values": list(WAVELENGTHS),
                                }
                            ],
                        },
                    }
                ],
                "data system document": {
                    "file name": "canonical.asm.json",
                    "ASM converter name": "spectra-io",
                    "ASM converter version": "0.1.0",
                },
            },
        },
    }


def build_asm_json() -> str:
    """Serialise the canonical document the way the writer does."""
    return json.dumps(build_asm_document(), indent=2, ensure_ascii=False) + "\n"


def generate_allotrope_asm(path: Path | str) -> None:
    """Write a deterministic ``.asm.json`` fixture."""
    Path(path).write_text(build_asm_json(), encoding="utf-8", newline="\n")
