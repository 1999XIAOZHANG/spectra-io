"""Read Varian / Agilent Cary ``.DSW`` and ``.BSW`` UV-Vis files.

A Cary file starts with a Pascal-string magic, carries a small legacy global
header and then one or more spectral blocks. Every block is preceded by a
256 byte ASCII metadata area and stores consecutive little-endian float32
``(wavelength, absorbance)`` pairs. ``.DSW`` usually holds one block, ``.BSW``
several.

The blocks are located by content: a run of at least ``MIN_POINTS`` plausible
wavelength/absorbance pairs with a monotonic, bounded step. This is required
because the block offsets are not declared in a directory.
"""

from __future__ import annotations

import re
import struct
from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance, Signal

from .constants import (
    ABSORBANCE_MAX,
    ABSORBANCE_MIN,
    GLOBAL_END_OFFSET,
    GLOBAL_POINTS_OFFSET,
    GLOBAL_START_OFFSET,
    MAGIC,
    MAGIC_TEXT,
    META_KEY_PATTERN,
    METADATA_SIZE,
    MIN_POINTS,
    PAIR_DTYPE,
    STEP_MAX,
    STEP_MIN,
    TITLE_LENGTH,
    WAVELENGTH_MAX,
    WAVELENGTH_MIN,
)

META_RE = re.compile(META_KEY_PATTERN)


def read_cary(path: Path | str) -> Dataset:
    """Read a Cary ``.DSW`` / ``.BSW`` file into a Dataset."""
    path = Path(path)
    raw = path.read_bytes()
    _check_magic(raw, path.name)

    blocks = _find_blocks(raw)
    if not blocks:
        raise FormatError(
            f"{path.name} holds no readable Cary spectral block: expected "
            "consecutive float32 (wavelength, absorbance) pairs; export the "
            "spectrum as CSV or JCAMP-DX instead",
            format_name="agilent-cary",
        )

    file_type = _file_type(path)
    signals: list[Signal] = []
    metadata = Metadata()
    for index, block in enumerate(blocks):
        title, fields = _metadata_for(raw, block["offset"], index)
        x = block["x"]
        y = block["y"]
        reversed_axis = False
        if x.size > 1 and x[0] > x[-1]:
            x = x[::-1].copy()
            y = y[::-1].copy()
            reversed_axis = True
        signal = Signal(
            values=y,
            dims=("x",),
            coords={"x": Axis(x, unit="nm", label="wavelength")},
            role="sample",
            name=title,
        )
        signals.append(signal)

        metadata[f"cary.spectrum.{index}.title"] = title
        metadata[f"cary.spectrum.{index}.offset"] = block["offset"]
        metadata[f"cary.spectrum.{index}.points"] = int(x.size)
        if reversed_axis:
            metadata[f"cary.spectrum.{index}.reversed"] = True
        for key, value in fields.items():
            metadata[f"cary.spectrum.{index}.{key}"] = value

    metadata["cary.file_type"] = file_type
    metadata["cary.spectrum_count"] = len(signals)
    metadata["cary.data_interval"] = _data_interval(blocks[0]["x"])
    metadata["x.unit"] = "nm"
    metadata["y.unit"] = "absorbance"
    metadata.update(_global_header(raw))

    provenance = Provenance(
        format_name="agilent-cary",
        producer="Varian / Agilent",
        source_path=str(path),
        notes=("Cary WinUV wavelength scan", f"file_type={file_type}"),
    )
    return Dataset(signals=signals, metadata=metadata, provenance=provenance)


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head carries the Cary Pascal-string magic."""
    return head.startswith(MAGIC)


def _check_magic(raw: bytes, name: str) -> None:
    if len(raw) < len(MAGIC) or raw[: len(MAGIC)] != MAGIC:
        raise FormatError(
            f"{name} is not a Cary .DSW/.BSW file: expected the Pascal string "
            f"{MAGIC_TEXT.decode('ascii')!r}; export the spectrum as CSV or "
            "JCAMP-DX instead",
            format_name="agilent-cary",
        )


def _find_blocks(raw: bytes) -> list[dict]:
    """Locate every spectral block by scanning all eight byte alignments."""
    found: list[dict] = []
    skip_until = 0
    for align in range(8):
        count = (len(raw) - align) // 4
        if count < 2 * MIN_POINTS:
            continue
        count -= count % 2  # a pair needs two floats
        values = np.frombuffer(raw, dtype=PAIR_DTYPE, count=count, offset=align)
        x_all = values[0::2].astype(np.float64)
        y_all = values[1::2].astype(np.float64)
        if x_all.size < MIN_POINTS:
            continue

        valid = (
            np.isfinite(x_all)
            & np.isfinite(y_all)
            & (x_all >= WAVELENGTH_MIN)
            & (x_all <= WAVELENGTH_MAX)
            & (y_all >= ABSORBANCE_MIN)
            & (y_all <= ABSORBANCE_MAX)
        )
        if not valid.any():
            continue
        steps = x_all[1:] - x_all[:-1]
        step_ok = (np.abs(steps) >= STEP_MIN) & (np.abs(steps) <= STEP_MAX)
        mask = valid[:-1] & valid[1:] & step_ok

        for index in np.flatnonzero(mask):
            start = align + int(index) * 8
            if start < skip_until:
                continue
            last = int(index) + 1
            direction = 1.0 if steps[index] > 0 else -1.0
            while last + 1 < x_all.size:
                step = x_all[last + 1] - x_all[last]
                if direction > 0:
                    continues = STEP_MIN <= step <= STEP_MAX
                else:
                    continues = -STEP_MAX <= step <= -STEP_MIN
                if not continues or not valid[last + 1]:
                    break
                last += 1
            points = last - int(index) + 1
            if points < MIN_POINTS:
                continue
            end = align + (last + 1) * 8
            found.append(
                {
                    "offset": start,
                    "end_offset": end,
                    "x": x_all[int(index) : last + 1].copy(),
                    "y": y_all[int(index) : last + 1].copy(),
                }
            )
            skip_until = end

    found.sort(key=lambda block: block["offset"])
    unique: list[dict] = []
    for block in found:
        if unique and block["offset"] < unique[-1]["end_offset"]:
            continue
        unique.append(block)
    return unique


def _metadata_for(raw: bytes, offset: int, index: int) -> tuple[str, dict[str, str]]:
    """Read the 256 byte metadata block that precedes a spectral block."""
    start = max(0, offset - METADATA_SIZE)
    block = raw[start:offset]
    fields: dict[str, str] = {}
    tokens: list[str] = []
    for chunk in re.split(rb"[\x00\r\n]+", block):
        text = chunk.decode("latin-1", errors="replace").strip()
        if not text:
            continue
        tokens.append(text)
        match = META_RE.match(text)
        if match:
            fields[match.group(1).strip()] = match.group(2).strip()

    title = fields.get("Sample Title")
    if not title:
        for token in tokens:
            if any(character.isalnum() for character in token):
                title = token
                break
    if not title:
        head = block[:TITLE_LENGTH].split(b"\x00", 1)[0].decode("latin-1", errors="replace")
        title = head.strip()
    return title or f"Spectrum_{index + 1}", fields


def _data_interval(x: np.ndarray) -> float | None:
    if x.size < 2:
        return None
    steps = np.abs(np.diff(x))
    if steps.size == 0:
        return None
    return float(np.median(steps))


def _global_header(raw: bytes) -> dict[str, object]:
    """Extract the legacy global header as optional metadata."""
    metadata: dict[str, object] = {}
    if len(raw) < GLOBAL_POINTS_OFFSET + 4:
        return metadata
    end = struct.unpack_from("<f", raw, GLOBAL_END_OFFSET)[0]
    start = struct.unpack_from("<f", raw, GLOBAL_START_OFFSET)[0]
    points = struct.unpack_from("<i", raw, GLOBAL_POINTS_OFFSET)[0]
    if WAVELENGTH_MIN <= end <= WAVELENGTH_MAX:
        metadata["cary.global_end_wavelength"] = float(end)
    if WAVELENGTH_MIN <= start <= WAVELENGTH_MAX:
        metadata["cary.global_start_wavelength"] = float(start)
    if 0 < points <= 100000:
        metadata["cary.global_points"] = int(points)
    return metadata


def _file_type(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".dsw":
        return "DSW"
    if suffix == ".bsw":
        return "BSW"
    return "CARY"
