"""Deterministic MFR-7 sun photometer fixture generator."""

from __future__ import annotations

from pathlib import Path

#: Filter wavelengths of a synthetic MFR-7.
CHANNELS = (415, 500, 614, 673, 870, 940)


def build_mfr_sun_photometer(*, n_records: int = 8) -> str:
    """Build a fixed-channel MFR-7 text export."""
    lines = [
        "MFR-7 Sun Photometer",
        "Site: Mauna Loa",
        "Latitude: 19.536",
        "Longitude: -155.576",
        "Altitude: 3397",
        "Record Date Time AirMass " + " ".join(f"Channel_{channel}" for channel in CHANNELS),
    ]
    for record in range(n_records):
        values = []
        for channel in CHANNELS:
            values.append(f"{1000.0 + 3.0 * channel + 4.0 * record:.3f}")
        lines.append(
            f"{record + 1} 2026-01-01 12:{record:02d}:00 "
            f"{1.0 + 0.01 * record:.4f} " + " ".join(values)
        )
    return "\n".join(lines) + "\n"


def generate_mfr_sun_photometer(path: Path | str) -> None:
    """Write a deterministic MFR fixture."""
    Path(path).write_text(build_mfr_sun_photometer(), encoding="utf-8", newline="\n")
