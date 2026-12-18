"""Read PP Systems UniSpec SC / DC exports.

The export is an optional key/value preamble followed by an axis-first table:
an explicit wavelength column and one numeric column per channel. ``.SPT``
comes from the single channel SC, ``.SPU`` from the dual channel DC.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from spectra_io import (
    ROLE_REFERENCE,
    ROLE_SAMPLE,
    Axis,
    Dataset,
    FormatError,
    Metadata,
    Provenance,
    Signal,
)
from spectra_io.table import TableData, parse_axis_first_table

from .constants import (
    AXIS_HINTS,
    CHANNEL_HINTS,
    DEFAULT_AXIS_UNIT,
    EXTENSIONS,
    PREAMBLE_HINTS,
    REFLECTANCE_HINTS,
    TARGET_HINTS,
    VARIANTS,
    WHITE_HINTS,
)


def read_unispec(path: Path | str) -> Dataset:
    """Read a UniSpec export into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_unispec(text, source_path=str(path), suffix=path.suffix.lower())


def parse_unispec(text: str, *, source_path: str | None = None, suffix: str = "") -> Dataset:
    """Parse the text of a UniSpec export."""
    table = parse_axis_first_table(text, format_name="pp-systems-unispec")
    variant = VARIANTS.get(suffix.lower(), "sc")
    labels = [label.strip() for label in table.header[1:]]
    layout = _layout(labels, variant)

    signals = [
        _make_signal(table, table.columns[column], name, role, unit)
        for name, role, unit, column in layout
    ]
    if not signals:
        raise FormatError(
            "the UniSpec export holds no numeric channel",
            format_name="pp-systems-unispec",
        )

    metadata = Metadata()
    for key, value in table.metadata.items():
        if key.startswith("table."):
            continue
        metadata[f"pp_systems.{key}"] = value
    metadata["pp_systems.variant"] = variant
    metadata["pp_systems.columns"] = labels
    metadata["pp_systems.signals"] = [name for name, _, _, _ in layout]
    metadata["pp_systems.axis_label"] = table.axis_label
    metadata["x.unit"] = table.axis_unit or DEFAULT_AXIS_UNIT

    axis = table.axis
    if axis.size > 1 and axis[0] > axis[-1]:
        axis = axis[::-1].copy()
        signals = [_flipped(signal, axis) for signal in signals]
        metadata["x.reversed"] = True

    return Dataset.from_signals(
        signals,
        metadata=metadata,
        provenance=Provenance(
            format_name="pp-systems-unispec",
            producer="PP Systems UniSpec",
            source_path=source_path,
            notes=(f"UniSpec {variant.upper()} axis-first export",),
        ),
    )


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like a UniSpec export.

    Both an explicit wavelength column and a UniSpec style preamble (or an
    axis label that names the wavelength) are required, so a generic
    ``.SPT``/``.SPU`` table is not stolen from the neutral reader.
    """
    if suffix.lower() not in EXTENSIONS:
        return False
    text = head.decode("utf-8", errors="replace")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if len(lines) < 2:
        return False
    has_preamble = any(hint in text.lower() for hint in PREAMBLE_HINTS)
    for index, line in enumerate(lines):
        cells = _cells(line)
        if len(cells) < 2:
            continue
        if not any(hint in cells[0].lower() for hint in AXIS_HINTS):
            continue
        if index + 1 >= len(lines) or not _numeric_row(lines[index + 1]):
            continue
        return has_preamble or "wave" in line.lower()
    return False


def _layout(labels: list[str], variant: str) -> list[tuple[str, str, str | None, int]]:
    """Assign a signal name, role and unit to every numeric column."""
    layout: list[tuple[str, str, str | None, int]] = []
    dn_columns = 0
    for index, label in enumerate(labels):
        lowered = label.lower()
        if any(hint in lowered for hint in REFLECTANCE_HINTS):
            layout.append(("reflectance", ROLE_SAMPLE, "%", index))
        elif "dn" in lowered or "count" in lowered:
            if any(hint in lowered for hint in WHITE_HINTS):
                layout.append(("dn_white", ROLE_REFERENCE, None, index))
            elif any(hint in lowered for hint in TARGET_HINTS):
                layout.append(("dn_target", ROLE_SAMPLE, None, index))
            elif variant == "dc" or any(hint in lowered for hint in CHANNEL_HINTS):
                name = "channel_a_dn" if dn_columns == 0 else "channel_b_dn"
                dn_columns += 1
                layout.append((name, ROLE_SAMPLE, None, index))
            else:
                layout.append(("dn", ROLE_SAMPLE, None, index))
        else:
            layout.append((_slug(label, index), ROLE_SAMPLE, None, index))
    # The processed column becomes the primary signal when the export has one.
    layout.sort(key=lambda entry: _rank(entry[0]))
    return layout


def _rank(name: str) -> int:
    order = {"reflectance": 0, "dn_target": 1, "dn_white": 2, "dn": 3}
    return order.get(name, 10)


def _slug(label: str, index: int) -> str:
    cleaned = "".join(
        character if character.isalnum() else "_" for character in label.lower()
    ).strip("_")
    return cleaned or f"signal_{index + 1}"


def _make_signal(
    table: TableData, values: np.ndarray, name: str, role: str, unit: str | None
) -> Signal:
    return Signal(
        values=values,
        dims=("x",),
        coords={
            "x": Axis(
                table.axis,
                unit=table.axis_unit or DEFAULT_AXIS_UNIT,
                label=table.axis_label,
            )
        },
        role=role,
        name=name,
    )


def _flipped(signal: Signal, axis: np.ndarray) -> Signal:
    return Signal(
        values=signal.values[::-1].copy(),
        dims=signal.dims,
        coords={"x": Axis(axis, unit=signal.x.unit, label=signal.x.label)},
        role=signal.role,
        name=signal.name,
        axis_dim=signal.axis_dim,
    )


def _cells(line: str) -> list[str]:
    if "," in line:
        return [cell.strip() for cell in line.split(",")]
    if "\t" in line:
        return [cell.strip() for cell in line.split("\t")]
    return line.split()


def _numeric_row(line: str) -> bool:
    cells = _cells(line)
    if len(cells) < 2:
        return False
    for cell in cells:
        try:
            float(cell)
        except ValueError:
            return False
    return True


__all__ = ["detect", "parse_unispec", "read_unispec"]
