"""Single-file and ``.D`` directory readers for Agilent ChemStation.

A ``.ch`` file is one chromatographic signal. A ``.uv`` file is a DAD spectrum
with a wavelength axis and one series per retention time. A ``.D`` directory
bundles several channels; the first ``.ch`` (by file name) becomes the primary
signal.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

from spectra_io import Dataset, FormatError, Metadata, Provenance

from .ch import ChannelData, channel_name, read_ch
from .constants import (
    FORMAT_NAME,
    OFFSET_TYPE_NUMBER,
    PRODUCER,
    SUGGESTION,
    UV_TYPES,
)
from .header import read_string
from .uv import read_uv

CHANNEL_SUFFIXES = (".ch", ".uv")


def read_agilent_chemstation(path: Path | str) -> Dataset:
    """Read a ChemStation file or a ``.D`` directory into a Dataset."""
    path = Path(path)
    if path.is_dir():
        return read_directory(path)
    return _read_file(path)


def _read_file(path: Path) -> Dataset:
    raw = path.read_bytes()
    data = _decode_channel(raw, path)

    metadata = Metadata()
    metadata["vendor"] = data.vendor
    notes = ["public_header_layout"]
    if data.vendor.get("axis_degraded"):
        notes.append("time_axis_degraded")
    if data.spec_revision.startswith("uv-"):
        if data.vendor.get("time_unit_unverified"):
            notes.append("time_unit_unverified")
        else:
            notes.append("time_unit_ms")
    provenance = Provenance(
        format_name=FORMAT_NAME,
        producer=PRODUCER,
        source_path=str(path),
        spec_revision=data.spec_revision,
        notes=tuple(notes),
    )
    return Dataset(signals=(data.signal,), metadata=metadata, provenance=provenance)


def read_directory(path: Path) -> Dataset:
    """Read a ``.D`` directory as one dataset with one signal per channel."""
    entries = sorted(
        (
            entry
            for entry in path.iterdir()
            if entry.is_file() and entry.suffix.lower() in CHANNEL_SUFFIXES
        ),
        key=lambda entry: entry.name.lower(),
    )
    if not entries:
        raise FormatError(
            f"{path.name}: no .ch or .uv channels found; {SUGGESTION}",
            format_name=FORMAT_NAME,
        )

    signals = []
    channels: list[dict[str, Any]] = []
    vendors: list[dict[str, Any]] = []
    primary = 0
    primary_found = False

    for entry in entries:
        data = _decode_channel(entry.read_bytes(), entry)
        name = channel_name(data.vendor, entry.name)
        signals.append(replace(data.signal, name=name))
        vendors.append(data.vendor)
        channels.append(
            {
                "file": entry.name,
                "name": name,
                "units": data.vendor.get("units"),
                "type": data.vendor.get("type"),
            }
        )
        if entry.suffix.lower() == ".ch" and not primary_found:
            primary = len(signals) - 1
            primary_found = True

    primary_vendor = vendors[primary]
    vendor: dict[str, Any] = {"directory": path.name, "channels": channels}
    for key in ("method", "instrument", "date", "notebook", "parent", "module", "software"):
        value = primary_vendor.get(key)
        if value:
            vendor[key] = value

    metadata = Metadata()
    metadata["vendor"] = vendor
    provenance = Provenance(
        format_name=FORMAT_NAME,
        producer=PRODUCER,
        source_path=str(path),
        spec_revision="directory",
        notes=("public_header_layout", "directory_bundle"),
    )
    return Dataset(
        signals=tuple(signals),
        primary=primary,
        metadata=metadata,
        provenance=provenance,
    )


def _decode_channel(raw: bytes, path: Path) -> ChannelData:
    file_size = path.stat().st_size
    type_no = read_string(raw, OFFSET_TYPE_NUMBER)
    if type_no in UV_TYPES:
        return read_uv(raw, source=path.name, file_size=file_size)
    return read_ch(raw, source=path.name, file_size=file_size)
