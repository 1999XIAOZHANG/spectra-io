"""Deterministic Microtops / AERONET MAN fixture generators."""

from __future__ import annotations

from pathlib import Path

#: Filter wavelengths of a synthetic Microtops.
CHANNELS = (1020, 870, 675, 500, 440, 380)


def build_microtops(*, n_records: int = 12) -> str:
    """Build a Microtops comma-separated text export."""
    lines = [
        "Microtops II Sun Photometer",
        "Site: La Jolla",
        "Operator: spectra-io",
        "Date,Time," + ",".join(f"AOT_{channel}" for channel in CHANNELS),
    ]
    for record in range(n_records):
        values = []
        for position, _channel in enumerate(CHANNELS):
            value = 0.02 + 0.01 * position + 0.001 * record
            values.append("-999" if record == 3 and position == 0 else f"{value:.6f}")
        lines.append(f"2026-01-{record + 1:02d},12:{record:02d}:00," + ",".join(values))
    return "\n".join(lines) + "\n"


def build_aeronet_man(*, n_records: int = 6) -> str:
    """Build an AERONET Maritime Aerosol Network text export."""
    channels = (380, 440, 500, 675, 870)
    lines = [
        "Maritime Aerosol Network",
        "Version 3: Level 1.5",
        "Campaign: Okeanos",
        "Date(dd:mm:yyyy),Time(hh:mm:ss),"
        + ",".join(f"AOD_{channel}nm" for channel in channels)
        + ","
        + ",".join(f"STD_{channel}nm" for channel in channels),
    ]
    for record in range(n_records):
        aod = [f"{0.05 + 0.01 * index + 0.002 * record:.6f}" for index in range(len(channels))]
        std = [f"{0.002 + 0.0001 * index:.6f}" for index in range(len(channels))]
        lines.append(f"{record + 1:02d}:01:2026,12:{record:02d}:00," + ",".join(aod + std))
    return "\n".join(lines) + "\n"


def generate_microtops_sun_photometer(path: Path | str) -> None:
    """Write a deterministic Microtops fixture."""
    Path(path).write_text(build_microtops(), encoding="utf-8", newline="\n")
