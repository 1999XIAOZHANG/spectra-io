"""Read Agilent/Varian VNMR ``fid`` + ``procpar`` directories.

The raw FID is the measurement, so it becomes a single signal with role ``fid``
and a time axis in seconds. ``procpar`` supplies the sweep width; the binary
file supplies its own block layout. Nothing is guessed: an implausible file
header, a missing ``sw`` or a multi-trace file raises
:class:`~spectra_io.FormatError` with an export suggestion.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from spectra_io import ROLE_FID, Axis, Dataset, FormatError, Metadata, Provenance, Signal

from .constants import (
    BLOCK_HEADER_BYTES,
    FILE_HEADER_BYTES,
    ITEM_SIZE_DTYPES,
    PRODUCER,
    STATUS_16,
    STATUS_32,
    STATUS_FLOAT,
    STATUS_MOTOROLA,
    TIME_UNIT,
)

FORMAT_NAME = "agilent-varian-nmr"

_SUGGESTION = "Export the FID as JCAMP-DX or CSV from VnmrJ and read that instead."


@dataclass(frozen=True)
class VarianHeader:
    """The decoded ``VDataFileHead`` plus the byte order we read it with."""

    nblocks: int
    ntraces: int
    np: int
    ebytes: int
    tbytes: int
    bbytes: int
    vers_id: int
    status: int
    nbheaders: int
    header_order: str


def read_agilent_varian_nmr(path: Path | str) -> Dataset:
    """Read an Agilent/Varian ``fid`` + ``procpar`` directory into a Dataset."""
    path = Path(path)
    if not path.is_dir():
        raise FormatError(
            f"{path.name} is not a Varian dataset directory (.fid). {_SUGGESTION}",
            format_name=FORMAT_NAME,
        )
    fid_path = path / "fid"
    procpar_path = path / "procpar"
    if not fid_path.is_file() or not procpar_path.is_file():
        raise FormatError(
            f"{path.name} needs both 'fid' and 'procpar'. {_SUGGESTION}",
            format_name=FORMAT_NAME,
        )

    params = _parse_procpar(procpar_path)
    sw = _number(params.get("sw"))
    if sw is None or sw <= 0:
        raise FormatError(
            f"{procpar_path.name} has no positive 'sw' sweep width; cannot build the "
            "time axis. " + _SUGGESTION,
            format_name=FORMAT_NAME,
        )

    raw = fid_path.read_bytes()
    header = _parse_file_header(raw)
    values = _read_traces(raw, header)
    if values.size < 2:
        raise FormatError(
            f"{fid_path.name} holds no complex points. {_SUGGESTION}",
            format_name=FORMAT_NAME,
        )
    real = values[0::2]
    time = np.arange(real.size, dtype=np.float64) / sw

    metadata = Metadata()
    for key, value in params.items():
        metadata[f"procpar.{key}"] = value
    metadata["varian.header.nblocks"] = header.nblocks
    metadata["varian.header.ntraces"] = header.ntraces
    metadata["varian.header.np"] = header.np
    metadata["varian.header.ebytes"] = header.ebytes
    metadata["varian.header.tbytes"] = header.tbytes
    metadata["varian.header.bbytes"] = header.bbytes
    metadata["varian.header.nbheaders"] = header.nbheaders
    metadata["varian.header.vers_id"] = header.vers_id
    metadata["varian.header.status"] = header.status
    metadata["varian.header.byte_order"] = header.header_order
    metadata["varian.fid.complex_points"] = int(real.size)

    signal = Signal(
        values=real,
        dims=("x",),
        coords={"x": Axis(time, unit=TIME_UNIT, label="time")},
        role=ROLE_FID,
        name="fid",
    )
    provenance = Provenance(
        format_name=FORMAT_NAME,
        producer=PRODUCER,
        source_path=str(path),
        spec_revision="VnmrJ fid/procpar",
        notes=("synthetic fixture only; no real instrument file verified",),
    )
    return Dataset(signals=(signal,), metadata=metadata, provenance=provenance)


# --------------------------------------------------------------------------- #
# binary
# --------------------------------------------------------------------------- #


def _parse_file_header(raw: bytes) -> VarianHeader:
    if len(raw) < FILE_HEADER_BYTES:
        raise FormatError(
            f"the fid file is {len(raw)} bytes, shorter than a {FILE_HEADER_BYTES}-byte "
            "Varian file header. " + _SUGGESTION,
            format_name=FORMAT_NAME,
        )
    for order in (">", "<"):
        nblocks, ntraces, np_, ebytes, tbytes, bbytes = struct.unpack(order + "6i", raw[:24])
        vers_id, status = struct.unpack(order + "2h", raw[24:28])
        (nbheaders,) = struct.unpack(order + "i", raw[28:32])
        if _plausible(nblocks, ntraces, np_, ebytes, tbytes, bbytes, nbheaders):
            return VarianHeader(
                nblocks=nblocks,
                ntraces=ntraces,
                np=np_,
                ebytes=ebytes,
                tbytes=tbytes,
                bbytes=bbytes,
                vers_id=vers_id,
                status=status & 0xFFFF,
                nbheaders=nbheaders,
                header_order=order,
            )
    raise FormatError(
        "the fid file has no plausible Varian VDataFileHead; refusing to guess. " + _SUGGESTION,
        format_name=FORMAT_NAME,
    )


def _plausible(
    nblocks: int,
    ntraces: int,
    np_: int,
    ebytes: int,
    tbytes: int,
    bbytes: int,
    nbheaders: int,
) -> bool:
    return (
        1 <= nblocks <= 1_000_000
        and 1 <= ntraces <= 4096
        and np_ > 0
        and ebytes in (1, 2, 4, 8)
        and tbytes > 0
        and bbytes >= nbheaders * BLOCK_HEADER_BYTES + tbytes
        and 1 <= nbheaders <= 64
    )


def _read_traces(raw: bytes, header: VarianHeader) -> np.ndarray:
    if header.ntraces != 1:
        raise FormatError(
            f"the fid file has {header.ntraces} traces per block; multi-trace 2D data "
            "is not supported by this reader. " + _SUGGESTION,
            format_name=FORMAT_NAME,
        )
    dtype = _data_dtype(header)
    order = ">" if header.status & STATUS_MOTOROLA else "<"
    source = np.dtype(f"{order}{dtype}")
    if header.tbytes < header.np * header.ebytes:
        raise FormatError(
            f"the fid block is {header.tbytes} bytes but {header.np} points need "
            f"{header.np * header.ebytes}. {_SUGGESTION}",
            format_name=FORMAT_NAME,
        )

    traces: list[np.ndarray] = []
    offset = FILE_HEADER_BYTES
    for _ in range(header.nblocks):
        data_start = offset + header.nbheaders * BLOCK_HEADER_BYTES
        data_end = data_start + header.tbytes
        block_end = offset + header.bbytes
        if data_end > len(raw):
            raise FormatError(
                f"the fid file is truncated: block data ends at {data_end} but the file "
                f"has {len(raw)} bytes. " + _SUGGESTION,
                format_name=FORMAT_NAME,
            )
        trace = np.frombuffer(raw, dtype=source, count=header.np, offset=data_start)
        traces.append(trace.astype(np.float64))
        offset = block_end

    values = np.concatenate(traces)
    if values.size % 2:
        raise FormatError(
            f"the fid file holds {values.size} points, which is not a whole number of "
            "complex pairs. " + _SUGGESTION,
            format_name=FORMAT_NAME,
        )
    return values


def _data_dtype(header: VarianHeader) -> str:
    if header.status & STATUS_FLOAT:
        if header.ebytes == 8:
            return "f8"
        if header.ebytes == 4:
            return "f4"
        raise FormatError(
            f"float status with ebytes={header.ebytes} is not supported. {_SUGGESTION}",
            format_name=FORMAT_NAME,
        )
    if header.status & STATUS_32:
        return "i4"
    if header.status & STATUS_16:
        return "i2"
    try:
        return ITEM_SIZE_DTYPES[header.ebytes]
    except KeyError as exc:
        raise FormatError(
            f"cannot map the Varian ebytes={header.ebytes} to a numeric type. " + _SUGGESTION,
            format_name=FORMAT_NAME,
        ) from exc


# --------------------------------------------------------------------------- #
# procpar
# --------------------------------------------------------------------------- #


def _parse_procpar(path: Path) -> dict[str, str]:
    params: dict[str, str] = {}
    text = path.read_text(encoding="utf-8", errors="replace")
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        params[parts[0].lower()] = parts[1].strip('"')
    return params


def _number(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        return None
