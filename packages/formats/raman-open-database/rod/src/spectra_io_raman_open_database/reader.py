"""Read the Raman Open Database (ROD) text export.

ROD publishes one CIF 2.0 file per measured spectrum. The header carries the
sample, the instrument and the measurement metadata; the spectrum itself lives
in a ``loop_`` with one ``_raman_spectrum.*`` column for the shift and one for
the intensity. This reader parses that CIF subset only: it does not evaluate
the crystallographic data.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from spectra_io import Axis, Dataset, FormatError, Metadata, Provenance

from .constants import (
    CIF_MAGIC,
    EXTENSIONS,
    KEYWORDS,
    METADATA_TAGS,
    NUMERIC_TAGS,
    ROD_TAGS,
    SPECTRUM_X_TAG,
    SPECTRUM_Y_TAG,
    X_UNIT,
)

#: The plugin name, also used in provenance and error messages.
FORMAT_NAME = "raman-open-database"

#: Who publishes the files.
PRODUCER = "Raman Open Database (ROD)"

#: A CIF token: (kind, text) with kind in {"tag", "value", "keyword"}.
Token = tuple[str, str]


def read_rod(path: Path | str) -> Dataset:
    """Read a ROD ``.rod``/``.txt`` file into a Dataset."""
    path = Path(path)
    return parse_rod(_read_text(path), source_path=str(path))


def parse_rod(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse the text of a ROD CIF file."""
    blocks = _parse_blocks(list(_tokenize(text)))
    if not blocks:
        raise FormatError("the file holds no CIF data block", format_name=FORMAT_NAME)

    for block in blocks:
        spectrum = _spectrum(block["loops"])
        if spectrum is not None:
            x, y = spectrum
            return _dataset(
                x=x,
                y=y,
                block=block,
                n_blocks=len(blocks),
                source_path=source_path,
            )

    raise FormatError(
        "no _raman_spectrum loop with a raman_shift and an intensity column",
        format_name=FORMAT_NAME,
    )


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like a ROD CIF text file."""
    if suffix and suffix.lower() not in EXTENSIONS:
        return False
    if not head.lstrip(b"\xef\xbb\xbf \t\r\n").startswith(CIF_MAGIC.encode("ascii")):
        return False
    return any(tag in head for tag in ROD_TAGS)


def _read_text(path: Path) -> str:
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def _tokenize(text: str):
    """Yield CIF tokens, handling comments, quotes and semicolon text blocks."""
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            index += 1
            continue
        if line.startswith(";"):
            block: list[str] = []
            index += 1
            while index < len(lines) and not lines[index].startswith(";"):
                block.append(lines[index])
                index += 1
            index += 1
            yield "value", "\n".join(block).strip()
            continue
        for token in _split_line(line):
            lower = token.lower()
            if token.startswith("_"):
                yield "tag", token
            elif lower.startswith("data_") or lower.startswith("save_") or lower in KEYWORDS:
                yield "keyword", token
            else:
                yield "value", token
        index += 1


def _split_line(line: str) -> list[str]:
    """Split one CIF line on whitespace, keeping quoted values together."""
    tokens: list[str] = []
    index = 0
    while index < len(line):
        char = line[index]
        if char.isspace():
            index += 1
            continue
        if char in "'\"":
            quote = char
            index += 1
            start = index
            while index < len(line):
                if line[index] == quote and (index + 1 == len(line) or line[index + 1].isspace()):
                    break
                index += 1
            tokens.append(line[start:index])
            index += 1
            continue
        start = index
        while index < len(line) and not line[index].isspace():
            index += 1
        tokens.append(line[start:index])
    return tokens


def _parse_blocks(tokens: list[Token]) -> list[dict]:
    """Group tokens into CIF data blocks with their tags and loops."""
    blocks: list[dict] = []
    current: dict = {"code": "", "values": {}, "loops": []}
    index = 0
    while index < len(tokens):
        kind, value = tokens[index]
        lower = value.lower()
        if kind == "keyword" and lower.startswith("data_"):
            if current["values"] or current["loops"]:
                blocks.append(current)
            current = {"code": value[5:], "values": {}, "loops": []}
            index += 1
        elif kind == "keyword" and lower == "loop_":
            index += 1
            headers: list[str] = []
            while index < len(tokens) and tokens[index][0] == "tag":
                headers.append(tokens[index][1].lower())
                index += 1
            values: list[str] = []
            while index < len(tokens) and tokens[index][0] == "value":
                values.append(tokens[index][1])
                index += 1
            current["loops"].append((headers, values))
        elif kind == "tag":
            if index + 1 < len(tokens) and tokens[index + 1][0] == "value":
                current["values"].setdefault(lower, tokens[index + 1][1])
                index += 2
            else:
                current["values"].setdefault(lower, "")
                index += 1
        else:
            index += 1

    if current["values"] or current["loops"]:
        blocks.append(current)
    return blocks


def _spectrum(loops: list[tuple[list[str], list[str]]]) -> tuple[np.ndarray, np.ndarray] | None:
    """The shift/intensity columns of the first Raman spectrum loop."""
    for headers, values in loops:
        if SPECTRUM_X_TAG not in headers or SPECTRUM_Y_TAG not in headers:
            continue
        width = len(headers)
        x_index = headers.index(SPECTRUM_X_TAG)
        y_index = headers.index(SPECTRUM_Y_TAG)
        x_values: list[float] = []
        y_values: list[float] = []
        for start in range(0, len(values) - width + 1, width):
            row = values[start : start + width]
            try:
                shift = float(row[x_index])
                intensity = float(row[y_index])
            except ValueError:
                continue
            x_values.append(shift)
            y_values.append(intensity)
        if x_values:
            return np.asarray(x_values, dtype=np.float64), np.asarray(y_values, dtype=np.float64)
    return None


def _dataset(
    *,
    x: np.ndarray,
    y: np.ndarray,
    block: dict,
    n_blocks: int,
    source_path: str | None,
) -> Dataset:
    metadata = _metadata(block, n_points=int(x.size))
    if n_blocks > 1:
        metadata["rod.blocks"] = n_blocks

    if x.size > 1 and not np.all(np.diff(x) > 0):
        order = np.argsort(x, kind="stable")
        x = x[order]
        y = y[order]
        metadata["x.reordered"] = True

    provenance = Provenance(
        format_name=FORMAT_NAME,
        producer=PRODUCER,
        source_path=source_path,
        notes=("ROD CIF 2.0 text export", "public domain data"),
    )
    return Dataset(
        x=Axis(x, unit=X_UNIT, label="raman shift"),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def _metadata(block: dict, *, n_points: int) -> Metadata:
    metadata = Metadata()
    metadata["x.unit"] = X_UNIT
    metadata["y.label"] = "intensity"
    metadata["rod.n_points"] = n_points
    if block["code"]:
        metadata["rod.block"] = block["code"]

    values = block["values"]
    for tag, key in METADATA_TAGS.items():
        if tag not in values:
            continue
        raw = values[tag].strip()
        if not raw:
            continue
        metadata[key] = _number(raw) if tag in NUMERIC_TAGS else raw
    return metadata


def _number(text: str) -> float | str:
    try:
        return float(text)
    except ValueError:
        return text


__all__ = ["detect", "parse_rod", "read_rod"]
