"""Deterministic Si-Ware / Spectro API fixture generators."""

from __future__ import annotations

import json
import math
from pathlib import Path


def _wavelengths(n_points: int) -> list[float]:
    return [1100.0 + 20.0 * index for index in range(n_points)]


def _value(wavelength: float) -> float:
    return 0.15 + 0.55 * math.exp(-(((wavelength - 1450.0) / 100.0) ** 2))


def build_siware_api_json(*, n_points: int = 24) -> str:
    """Build a single-measurement API JSON payload."""
    wavelengths = _wavelengths(n_points)
    payload = {
        "measurement": {
            "id": "meas-0001",
            "timestamp": "2026-01-01T12:00:00Z",
            "operator": "spectra-io",
            "temperature": 22.5,
            "humidity": 41.0,
            "wavelength_units": "nm",
            "wavelengths": wavelengths,
            "absorbance": [round(_value(value), 8) for value in wavelengths],
            "instrument": {
                "vendor": "Si-Ware",
                "model": "NeoSpectra",
                "serial": "NS-001",
            },
            "predictions": {"protein": 12.4, "moisture": 8.7},
            "gps": {"latitude": 36.0, "longitude": -119.0},
        }
    }
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def build_siware_api_csv(*, n_points: int = 16) -> str:
    """Build the companion axis-first CSV stream."""
    lines = [
        "# Si-Ware API companion CSV stream",
        "Wavelength_nm,absorbance",
    ]
    for wavelength in _wavelengths(n_points):
        lines.append(f"{wavelength:.1f},{_value(wavelength):.8f}")
    return "\n".join(lines) + "\n"


def generate_siware_api(path: Path | str) -> None:
    """Write a deterministic Si-Ware API JSON fixture."""
    Path(path).write_text(build_siware_api_json(), encoding="utf-8", newline="\n")
