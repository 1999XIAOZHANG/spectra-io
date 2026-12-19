"""Read Bruker OPUS acquisition blocks (``.0``, ``.1``, ...).

Layout of an OPUS file:

    header (24 bytes)          magic, version, directory location
    directory (12 bytes/entry) type code, size in 32-bit words, absolute offset
    blocks                    parameter blocks and raw float32 data blocks

The blocks are **not** stored consecutively: every block is placed at the absolute
offset given by its directory entry, and the space between blocks can hold stale
copies of earlier blocks. Always go through the directory.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

from .constants import (
    CODE_1,
    CODE_3,
    DIRECTORY_ENTRY_SIZE,
    HEADER_SIZE,
    MAGIC,
    PARAM_END_KEY,
    PARAM_HEADER_SIZE,
    PARAM_KEY_SIZE,
    PARAM_LABELS,
    PARAM_TYPE_FLOAT64,
    PARAM_TYPE_INT32,
    X_UNITS,
    BlockType,
    decode_type,
)


@dataclass
class OpusBlock:
    """One entry of the block directory plus the bytes it points at."""

    type_int: int
    kind: BlockType
    size_bytes: int
    start: int
    data: bytes = b""


@dataclass
class OpusFile:
    """The parsed content of one OPUS file."""

    version: float = 0.0
    blocks: list[OpusBlock] = field(default_factory=list)
    parameters: dict[str, object] = field(default_factory=dict)
    spectra: list[dict] = field(default_factory=list)
    history: list[str] = field(default_factory=list)

    def to_dataset(self, source_path: str | None = None) -> Dataset:
        """Turn this file into the canonical Dataset."""
        return _build_dataset(self, source_path)


def read_opus(path: Path | str) -> Dataset:
    """Read an OPUS acquisition block into a Dataset."""
    path = Path(path)
    try:
        return parse_opus(path).to_dataset(source_path=str(path))
    except FormatError:
        raise
    except (ValueError, IndexError, KeyError, OverflowError, struct.error) as exc:
        raise FormatError(
            f"the OPUS file is malformed: {exc}",
            format_name="bruker-opus",
        ) from exc


def parse_opus(path: Path | str) -> OpusFile:
    """Parse an OPUS file into its blocks, parameters and spectra."""
    path = Path(path)
    buffer = path.read_bytes()

    if len(buffer) < HEADER_SIZE or buffer[:4] != MAGIC:
        raise FormatError(
            "not an OPUS file: expected magic 0a0afefe",
            format_name="bruker-opus",
        )

    version, directory_start, max_blocks, num_blocks = struct.unpack_from("<diii", buffer, 4)
    opus = OpusFile(version=version)

    entries: list[tuple[int, int, int]] = []
    for index in range(max(0, max_blocks)):
        offset = directory_start + DIRECTORY_ENTRY_SIZE * index
        if offset + DIRECTORY_ENTRY_SIZE > len(buffer):
            break
        type_int, size_words, start = struct.unpack_from("<3i", buffer, offset)
        if start <= 0:
            break
        entries.append((type_int, size_words, start))

    for type_int, size_words, start in entries:
        kind = decode_type(type_int)
        size_bytes = 4 * size_words
        data = buffer[start : start + size_bytes] if start < len(buffer) else b""
        block = OpusBlock(
            type_int=type_int, kind=kind, size_bytes=size_bytes, start=start, data=data
        )
        opus.blocks.append(block)

        if kind.is_history:
            opus.history.extend(_parse_history(data))
        elif kind.is_data_status:
            opus.spectra.append({"status": parse_parameters(data), "data": None, "kind": kind})
        elif kind.is_data:
            opus.spectra.append({"status": None, "data": block})
        elif not kind.is_directory:
            opus.parameters.update(parse_parameters(data))

    _pair_spectra(opus)
    return opus


def parse_parameters(block: bytes) -> dict[str, object]:
    """Parse the parameter entries of one OPUS parameter block."""
    parameters: dict[str, object] = {}
    position = 0
    while position + PARAM_HEADER_SIZE <= len(block):
        key = block[position : position + PARAM_KEY_SIZE].decode("latin-1").strip()
        if key == PARAM_END_KEY:
            break
        dtype, size = struct.unpack_from("<2h", block, position + 4)
        value_bytes = 2 * size
        start = position + PARAM_HEADER_SIZE
        raw = block[start : start + value_bytes]
        if len(raw) < value_bytes:
            break
        if dtype == PARAM_TYPE_INT32:
            value: object = struct.unpack_from("<i", raw, 0)[0] if len(raw) >= 4 else 0
        elif dtype == PARAM_TYPE_FLOAT64:
            value = struct.unpack_from("<d", raw, 0)[0] if len(raw) >= 8 else 0.0
        else:
            value = raw.split(b"\x00")[0].decode("latin-1").strip()
        parameters[key.upper()] = value
        position = start + value_bytes
    return parameters


def _parse_history(data: bytes) -> list[str]:
    """History blocks hold NUL separated text fragments."""
    fragments: list[str] = []
    for chunk in data.split(b"\x00"):
        if not chunk:
            continue
        for encoding in ("utf-8", "utf-16", "latin-1"):
            try:
                fragments.append(chunk.decode(encoding))
                break
            except UnicodeDecodeError:
                continue
    return fragments


def _pair_spectra(opus: OpusFile) -> None:
    """Attach each data-status block to the data block it describes."""
    statuses = [entry for entry in opus.spectra if entry["data"] is None]
    datas = [entry for entry in opus.spectra if entry["data"] is not None]

    for data_entry in datas:
        block = data_entry["data"]
        candidates = [
            entry
            for entry in statuses
            if entry["status"] is not None and _same_kind(block.kind, entry["kind"])
        ]
        if not candidates:
            continue
        chosen = candidates[0]
        if len(candidates) > 1:
            chosen = _match_by_extremes(block, candidates)
        data_entry["status"] = chosen["status"]
        data_entry["kind"] = block.kind


def _same_kind(data_kind: BlockType, status_kind: BlockType) -> bool:
    """A data block and its status block share everything but pos2."""
    return (
        data_kind.pos0 == status_kind.pos0
        and data_kind.pos1 == status_kind.pos1
        and data_kind.pos3 == status_kind.pos3
        and data_kind.pos4 == status_kind.pos4
        and data_kind.pos5 == status_kind.pos5
    )


def _match_by_extremes(block: OpusBlock, candidates: list[dict]) -> dict:
    """Pick the status block whose MNY/MXY agree with the data."""
    raw = np.frombuffer(block.data, dtype="<f4")
    if raw.size == 0:
        return candidates[0]
    minimum = float(raw.min())
    maximum = float(raw.max())
    for candidate in candidates:
        status = candidate["status"]
        mny = status.get("MNY")
        mxy = status.get("MXY")
        if not isinstance(mny, float) or not isinstance(mxy, float):
            continue
        if abs(mny - minimum) <= 1e-4 * max(1.0, abs(minimum)) and abs(mxy - maximum) <= 1e-4 * max(
            1.0, abs(maximum)
        ):
            return candidate
    return candidates[0]


def _build_dataset(opus: OpusFile, source_path: str | None) -> Dataset:
    """Turn the parsed file into the canonical Dataset."""
    entries = [entry for entry in opus.spectra if entry["data"] is not None]
    if not entries:
        raise FormatError("no data blocks found", format_name="bruker-opus")

    chosen = _pick_primary(entries)
    status = chosen["status"] or {}
    block = chosen["data"]

    npt = int(status.get("NPT", 0) or 0)
    dpf = int(status.get("DPF", 1) or 1)
    dtype = "<f4" if dpf == 1 else "<i4"
    width = np.dtype(dtype).itemsize
    if len(block.data) % width:
        raise FormatError(
            f"the OPUS data block at offset {block.start} holds {len(block.data)} bytes, "
            f"which is not a whole number of {dtype} samples; the file is truncated",
            format_name="bruker-opus",
        )
    raw = np.frombuffer(block.data, dtype=dtype)
    if npt and npt <= raw.size:
        raw = raw[:npt]
    scaling = status.get("CSF", 1.0)
    y = raw.astype(np.float64) * (float(scaling) if isinstance(scaling, (int, float)) else 1.0)

    first = float(status.get("FXV", 0.0) or 0.0)
    last = float(status.get("LXV", 0.0) or 0.0)
    x = np.linspace(first, last, y.size) if y.size else np.zeros(0)

    metadata = Metadata()
    for key, value in opus.parameters.items():
        metadata[f"opus.{key.lower()}"] = value
    for key, value in status.items():
        if key in {"NPT", "DPF", "CSF", "FXV", "LXV"}:
            continue
        metadata[f"opus.status.{key.lower()}"] = value

    unit_code = status.get("DXU")
    unit = X_UNITS.get(str(unit_code), str(unit_code)) if unit_code else None
    if unit_code:
        metadata["opus.dxu"] = unit_code

    reversed_axis = bool(x.size > 1 and x[0] > x[-1])
    if reversed_axis:
        x = x[::-1].copy()
        y = y[::-1].copy()
        metadata["x.reversed"] = True

    metadata["opus.blocks"] = [
        {
            "type": block.type_int,
            "kind": block.kind.kind,
            "size": block.size_bytes,
            "offset": block.start,
            "beam": CODE_1.get(block.kind.pos1),
            "quantity": CODE_3.get(block.kind.pos3),
        }
        for block in opus.blocks
    ]
    if opus.history:
        metadata["opus.history"] = "\n".join(opus.history)

    for key, label in PARAM_LABELS.items():
        if key in opus.parameters:
            metadata.set_path(f"opus.labels.{key.lower()}", label)

    provenance = Provenance(
        format_name="bruker-opus",
        producer=_producer(opus),
        source_path=source_path,
        notes=("OPUS acquisition block",),
    )

    return Dataset(
        x=Axis(x, unit=unit, label="x"),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _pick_primary(entries: list[dict]) -> dict:
    """Prefer the ratioed result, then the sample spectrum."""

    def rank(entry: dict) -> tuple[int, int]:
        kind = entry.get("kind") or BlockType()
        quantity = kind.pos3
        if quantity == 4:
            return (0, kind.pos1)
        if quantity == 5:
            return (1, kind.pos1)
        if quantity == 1:
            return (2, kind.pos1)
        return (9, kind.pos1)

    return sorted(entries, key=rank)[0]


def _producer(opus: OpusFile) -> str | None:
    """Build a producer string from the instrument parameters."""
    instrument = opus.parameters.get("INS")
    version = opus.parameters.get("VSN")
    parts = [str(part) for part in (instrument, version) if part]
    return " ".join(parts) if parts else None
