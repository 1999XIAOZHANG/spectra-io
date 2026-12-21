"""Axis-first spectral text tables.

Many instruments and conversion tools export a spectrum as a text table where
every row is one spectral point and the first column is the spectral axis. This
module holds that parsing so that several plugins can share it.
"""

from __future__ import annotations

import csv
import re

import numpy as np

from .errors import FormatError
from .model import Metadata

#: Delimiters tried when sniffing, in order of preference on ties.
DELIMITERS = (",", "\t", ";", " ")

#: Lines that start with one of these markers are comments.
COMMENT_PREFIXES = ("#", ";")

#: ``1,234`` / ``1,234.5``: thousands separated by commas.
COMMA_THOUSANDS_RE = re.compile(r"[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?")
#: ``1.234`` / ``1.234,5``: thousands separated by dots, optional decimal comma.
DOT_THOUSANDS_RE = re.compile(r"[+-]?\d{1,3}(?:\.\d{3})+(?:,\d+)?")
#: ``1,5``: a decimal comma without a thousands separator.
DECIMAL_COMMA_RE = re.compile(r"[+-]?\d+,\d+")
#: A valid unquoted thousands group: 1-3 leading digits, a comma, three digits.
#: The lookbehind rejects groups that continue a longer number or follow a
#: decimal point, so ``20.95,114.7`` stays a pair of numbers.
UNQUOTED_THOUSANDS_RE = re.compile(r"(?<![\d.])\d{1,3},\d{3}(?!\d)")
#: ``Wavenumber (cm-1)``: a label with an optional unit in brackets.
LABEL_UNIT_RE = re.compile(r"^(?P<name>.*?)\s*[\(\[](?P<unit>[^\)\]]+)[\)\]]\s*$")

#: Header names that mark the first column as the spectral axis.
AXIS_LABELS = (
    "x",
    "x-axis",
    "axis",
    "wavelength",
    "wavelengths",
    "wavelength_nm",
    "wavelength_um",
    "wavelength_cm-1",
    "wavenumber",
    "wavenumbers",
    "wavenumber_cm-1",
    "raman shift",
    "nm",
    "um",
)

#: Metadata keys that name the axis unit.
UNIT_KEYS = (
    "x units",
    "xunits",
    "x unit",
    "wavelength units",
    "wavelength_units",
    "units",
)

#: Metadata keys that declare the first column as the axis.
AXIS_KEYS = ("first column", "x axis", "axis", "x-axis", "x values")

#: Unit -> (unit, kind).
UNIT_KINDS = {
    "nm": ("nm", "wavelength"),
    "nanometer": ("nm", "wavelength"),
    "um": ("um", "wavelength"),
    "micron": ("um", "wavelength"),
    "cm-1": ("cm-1", "wavenumber"),
    "cm^-1": ("cm-1", "wavenumber"),
    "1/cm": ("cm-1", "wavenumber"),
    "raman shift": ("cm-1", "raman shift"),
}

#: A line that only holds numbers.
NUMBER_RE = re.compile(r"^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$")


class TableData:
    """The result of parsing an axis-first table."""

    def __init__(
        self,
        axis: np.ndarray,
        columns: list[np.ndarray],
        header: list[str],
        axis_label: str,
        axis_unit: str | None,
        axis_kind: str,
        metadata: Metadata,
        notes: list[str],
    ) -> None:
        self.axis = axis
        self.columns = columns
        self.header = header
        self.axis_label = axis_label
        self.axis_unit = axis_unit
        self.axis_kind = axis_kind
        self.metadata = metadata
        self.notes = notes

    @property
    def values(self) -> np.ndarray:
        """The table as a (points, series) array."""
        if not self.columns:
            return np.zeros((self.axis.size, 0), dtype=np.float64)
        if len(self.columns) == 1:
            return self.columns[0][:, None]
        return np.column_stack(self.columns)


def parse_axis_first_table(text: str, *, format_name: str = "table") -> TableData:
    """Parse an axis-first spectral table.

    The table may be preceded by a comment or key/value preamble. The header row
    names the axis in its first cell, and every following row is one spectral
    point.
    """
    lines = text.splitlines()
    metadata = Metadata()
    notes: list[str] = []
    delimiter = sniff_delimiter(lines)

    header_index = -1
    header: list[str] = []
    data_start = 0
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith(COMMENT_PREFIXES):
            _collect_comment(stripped, metadata, notes)
            continue
        if ":" in stripped and not _looks_numeric(stripped, delimiter):
            _collect_pair(stripped, metadata)
            continue
        candidate = split_row(stripped, delimiter)
        if len(candidate) < 2 and delimiter != " ":
            # Some exports align the header with spaces and the data with tabs.
            candidate = stripped.split()
        if len(candidate) < 2:
            continue
        if not _next_is_numeric(lines, index + 1, delimiter):
            continue
        if _looks_numeric(stripped, delimiter):
            header_index = index
            header = ["axis"] + [f"series_{column}" for column in range(1, len(candidate))]
            data_start = index
        else:
            header_index = index
            header = candidate
            data_start = index + 1
        break

    if header_index < 0:
        raise FormatError("no spectral table header found", format_name=format_name)

    axis_values: list[float] = []
    columns: list[list[float]] = [[] for _ in header[1:]]
    for lineno, line in enumerate(lines[data_start:], start=data_start + 1):
        stripped = line.strip()
        if not stripped or stripped.startswith(COMMENT_PREFIXES):
            continue
        if has_ambiguous_thousands(stripped):
            raise FormatError(
                f"line {lineno}: ambiguous thousands separator in {stripped!r}; "
                "quote the field or use another delimiter",
                format_name=format_name,
            )
        parts = split_row(stripped, delimiter, lineno=lineno, format_name=format_name)
        if len(parts) != len(header):
            notes.append(f"skipped a row with {len(parts)} cells")
            continue
        numbers = []
        broken = False
        for part in parts:
            value = number_or_none(part, delimiter)
            if value is None:
                broken = True
                break
            numbers.append(value)
        if broken:
            notes.append("skipped a row with a non numeric cell")
            continue
        axis_values.append(numbers[0])
        for column, value in zip(columns, numbers[1:], strict=False):
            column.append(value)

    if not axis_values:
        raise FormatError("the spectral table has no numeric rows", format_name=format_name)

    axis = np.asarray(axis_values, dtype=np.float64)
    unit, kind = axis_unit(header[0], metadata)
    metadata["table.axis_label"] = header[0]
    metadata["table.columns"] = header[1:]
    if notes:
        metadata["table.notes"] = notes[:10]

    return TableData(
        axis=axis,
        columns=[np.asarray(column, dtype=np.float64) for column in columns],
        header=header,
        axis_label=header[0],
        axis_unit=unit,
        axis_kind=kind,
        metadata=metadata,
        notes=notes,
    )


def axis_unit(label: str, metadata: Metadata) -> tuple[str | None, str]:
    """The unit and kind of the axis, from the header or the metadata."""
    lowered = label.strip().lower()
    for suffix, unit in (("_nm", "nm"), ("_um", "um"), ("_cm-1", "cm-1")):
        if lowered.endswith(suffix):
            return UNIT_KINDS.get(unit, (unit, "wavelength"))
    for key in UNIT_KEYS:
        value = metadata.get(key) or metadata.get(key.replace(" ", "_"))
        if isinstance(value, str) and value.strip():
            return UNIT_KINDS.get(value.strip().lower(), (value.strip(), "unknown"))
    if lowered in AXIS_LABELS:
        return None, "index"
    return None, "unknown"


def looks_like_axis_first(text: str, *, allow_headerless: bool = False) -> bool:
    """True when the text looks like an axis-first table."""
    lowered = text.lower()
    for key in AXIS_KEYS:
        if key in lowered:
            return True
    delimiter = sniff_delimiter(text.splitlines())
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith(COMMENT_PREFIXES):
            continue
        first = split_row(stripped, delimiter)[0].strip().lower()
        if first in AXIS_LABELS:
            return True
        break
    rows = [
        split_row(line.strip(), delimiter)
        for line in text.splitlines()
        if line.strip() and not line.strip().startswith(COMMENT_PREFIXES)
    ]
    if allow_headerless and len(rows) >= 2:
        width = len(rows[0])
        if (
            width >= 2
            and len(rows[1]) == width
            and all(number_or_none(cell, delimiter) is not None for cell in rows[0])
            and all(number_or_none(cell, delimiter) is not None for cell in rows[1])
        ):
            return True
    return False


def sniff_delimiter(lines: list[str]) -> str:
    """Pick the delimiter that gives the most consistent multi-column layout.

    Consistency is measured over the first rows rather than the header alone,
    so a header with spaces (``Wavenumber (cm-1), Absorbance``) cannot make
    whitespace win over the comma that splits every data row.
    """
    sample = [
        line.strip()
        for line in lines
        if line.strip() and not line.strip().startswith(COMMENT_PREFIXES)
    ][:50]
    if not sample:
        return DELIMITERS[0]

    best = DELIMITERS[0]
    best_key = (-1, -1, -1, -1)
    for order, candidate in enumerate(DELIMITERS):
        widths: list[int] = []
        for line in sample:
            try:
                record = next(csv.reader([line], delimiter=candidate, skipinitialspace=True))
            except csv.Error:
                continue
            widths.append(len(record))
        if not widths:
            continue
        mode_width = max(set(widths), key=lambda width: (widths.count(width), width))
        consistent = widths.count(mode_width)
        # A single-column layout is only a fallback: prefer a delimiter that
        # splits at least two rows into the same number (>= 2) of columns.
        multi_column = int(mode_width >= 2 and consistent >= 2)
        key = (multi_column, consistent, mode_width, -order)
        if key > best_key:
            best = candidate
            best_key = key
    return best


def split_row(
    line: str,
    delimiter: str,
    *,
    lineno: int | None = None,
    format_name: str = "table",
) -> list[str]:
    """Split one physical line, honouring quotes and converting csv errors."""
    if delimiter == " ":
        # Whitespace-delimited tables align columns with runs of spaces, which
        # csv.reader would turn into empty cells; collapse them instead.
        return line.split()
    try:
        return next(csv.reader([line], delimiter=delimiter, skipinitialspace=True))
    except csv.Error as exc:
        where = f"line {lineno}: " if lineno is not None else ""
        raise FormatError(f"{where}{exc}", format_name=format_name) from exc


def number_or_none(text: str, delimiter: str) -> float | None:
    """Return the float value of a cell, or None when it is not a number.

    Accepts plain numbers and the localised forms a quoted cell may carry:
    ``1,234.5`` (comma thousands), ``1.234,5`` (dot thousands plus decimal
    comma) and, outside comma-delimited files, ``1,5`` (decimal comma).
    """
    text = text.strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        pass

    localised: str | None = None
    if DOT_THOUSANDS_RE.fullmatch(text):
        localised = text.replace(".", "").replace(",", ".")
    elif delimiter != "," and DECIMAL_COMMA_RE.fullmatch(text):
        localised = text.replace(",", ".")
    elif COMMA_THOUSANDS_RE.fullmatch(text):
        localised = text.replace(",", "")
    if localised is None:
        return None
    try:
        return float(localised)
    except ValueError:
        return None


def has_ambiguous_thousands(line: str) -> bool:
    """True when a comma group is more likely a thousands separator.

    A two-column integer row such as ``1,234`` stays two columns: the comma is
    the last delimiter and the group has no decimal part. The group is
    ambiguous when it is followed by another unquoted comma (so it is not the
    last column) or by a decimal part (``1,234.5``).
    """
    masked = mask_quoted(line)
    for match in UNQUOTED_THOUSANDS_RE.finditer(masked):
        tail = masked[match.end() :]
        if tail.startswith(".") or "," in tail:
            return True
    return False


def mask_quoted(line: str) -> str:
    """Replace quoted spans with spaces so their commas are not inspected."""
    out: list[str] = []
    in_quotes = False
    index = 0
    while index < len(line):
        char = line[index]
        if char == '"':
            if in_quotes and index + 1 < len(line) and line[index + 1] == '"':
                out.extend((" ", " "))
                index += 2
                continue
            in_quotes = not in_quotes
            out.append(" ")
        else:
            out.append(" " if in_quotes else char)
        index += 1
    return "".join(out)


def column_label(name: str) -> tuple[str, str | None]:
    """Split ``Wavenumber (cm-1)`` into ``("Wavenumber", "cm-1")``."""
    text = name.strip()
    match = LABEL_UNIT_RE.match(text)
    if match:
        base = match.group("name").strip()
        unit = match.group("unit").strip()
        return base, unit or None
    lowered = text.lower()
    for suffix, unit in (("_cm-1", "cm-1"), ("_nm", "nm"), ("_um", "um")):
        if lowered.endswith(suffix):
            return text[: -len(suffix)].strip(), unit
    return text, None


def _collect_comment(line: str, metadata: Metadata, notes: list[str]) -> None:
    """Keep a comment line as a note, or as metadata when it is a pair."""
    body = line.lstrip(";#").strip()
    if ":" in body:
        _collect_pair(body, metadata)
        return
    notes.append(body)


def _collect_pair(line: str, metadata: Metadata) -> None:
    """Store a key: value line as metadata."""
    key, _, value = line.partition(":")
    key = key.strip().lower().replace(" ", "_")
    value = value.strip()
    if key:
        metadata[key] = value


def _looks_numeric(text: str, delimiter: str) -> bool:
    """True when every non-empty cell of the line is a number."""
    cells = [cell for cell in split_row(text.strip(), delimiter) if cell.strip()]
    if not cells:
        return False
    return all(number_or_none(cell, delimiter) is not None for cell in cells)


def _next_is_numeric(lines: list[str], start: int, delimiter: str) -> bool:
    """True when the next non empty line holds numbers."""
    for line in lines[start:]:
        stripped = line.strip()
        if not stripped or stripped.startswith(COMMENT_PREFIXES):
            continue
        return _looks_numeric(stripped, delimiter)
    return False
