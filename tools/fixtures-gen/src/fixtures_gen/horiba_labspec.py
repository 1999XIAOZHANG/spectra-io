"""Deterministic Horiba LabSpec fixture generators.

``build_labspec`` and ``build_labspec_series`` cover the ``#key=value`` text
exports, ``build_l6s`` covers the LabSpec 6 single-spectrum container and
``build_labspec_xml`` covers the ``LSX_`` XML export.
"""

from __future__ import annotations

import math
import struct
from pathlib import Path

#: LabSpec 6 container tags, mirrored from the l6m generator.
L6_MAGIC = b"LabSpec6"
L6_TYPE_TAG = b"typm\x01\x00\x00\x00"
L6_UNIT_TAG = b"uni\x7c\x01\x00\x00\x00"
L6_COUNT_TAG = bytes.fromhex("dbd46c7d")
L6_DATA_TAG = bytes.fromhex("e374616d")


def _l6_block(label: str, unit: str, values: list[float]) -> bytes:
    """One tagged float32 payload of a LabSpec 6 container."""
    out = bytearray()
    out += L6_TYPE_TAG + label.encode("ascii") + b"\x00"
    out += b"\x00" * 6
    out += L6_UNIT_TAG + unit.encode("ascii") + b"\x00"
    out += b"\x00" * 6
    out += L6_COUNT_TAG + b"\x00" * 8 + struct.pack("<I", len(values))
    out += L6_DATA_TAG + b"\x00" * 12 + struct.pack(f"<{len(values)}f", *values)
    return bytes(out)


def _intensity(points: int, index: int = 0) -> list[float]:
    values = []
    for point in range(points):
        peak = math.exp(-(((point - (4 + index)) / 2.5) ** 2))
        values.append(round(10.0 + 900.0 * peak, 6))
    return values



def build_labspec(*, n_points: int = 32) -> str:
    """Build a two column LabSpec text export."""
    lines = [
        "#Instrument=\tLabRAM",
        "#Acq. Time=2024/03/17 10:20:30",
        "#AxisType[0]=Wavelength",
        "#AxisUnit[0]=cm-1",
        "#AxisType[1]=Intensity",
        "#AxisUnit[1]=counts",
    ]
    for index in range(n_points):
        x = 200.0 + 2.0 * index
        value = math.exp(-(((x - 320.0) / 40.0) ** 2))
        lines.append(f"{x:.4f} {value:.8f}")
    return "\n".join(lines) + "\n"


def build_labspec_series(*, n_points: int = 16, n_spectra: int = 3) -> str:
    """Build a LabSpec export where every row is one spectrum."""
    lines = [
        "#Instrument=\tLabRAM",
        "#Acq. Time=2024/03/17 10:20:30",
        "#AxisType[1]=Raman Shift",
        "#AxisUnit[1]=cm-1",
        "\t" + "\t".join(f"{100.0 + index:.4f}" for index in range(n_points)),
    ]
    for spectrum in range(n_spectra):
        cells = [f"{float(spectrum):.4f}"]
        for index in range(n_points):
            x = 100.0 + index
            cells.append(f"{math.exp(-(((x - 110.0) / 8.0) ** 2)) * (1.0 + 0.1 * spectrum):.8f}")
        lines.append("\t" + "\t".join(cells))
    return "\n".join(lines) + "\n"


def build_l6s(
    *,
    points: int = 12,
    unit: str = "cm-1",
    start: float = 1000.0,
    step: float = 2.0,
    flags: int = 0,
) -> bytes:
    """Build a LabSpec 6 single-spectrum container.

    ``flags`` is written at offset 0x0c, so a caller can simulate the compressed
    (0x01) or byte-shuffled (0x04) containers the reader rejects.
    """
    body = bytearray(L6_MAGIC + b"\x00" * 40)
    struct.pack_into("<I", body, 0x0C, flags)
    axis = [round(start + step * point, 6) for point in range(points)]
    body += _l6_block("Spectr", unit, axis)
    body += _l6_block("Intens", "counts", _intensity(points))
    return bytes(body)


def _xml_row(values: list[float]) -> str:
    return " ".join(f"{value:.6f}" for value in values)


def _xml_element(identifier: str, body: str, *, fmt: str = "9") -> str:
    return f'<LSX Format="{fmt}" ID="{identifier}">{body}</LSX>'


def build_labspec_xml(
    *,
    points: int = 16,
    rows: int = 1,
    nav1: tuple[float, ...] = (),
    nav2: tuple[float, ...] = (),
    start: float = 100.0,
    step: float = 1.0,
    unit: str = "cm-1",
) -> str:
    """Build a LabSpec XML export with an axis and ``rows`` spectra."""
    if nav1 and nav2 and len(nav1) * len(nav2) != rows:
        raise ValueError("the navigation axes must multiply to the row count")
    if nav1 and not nav2 and len(nav1) != rows:
        raise ValueError("nav1 must match the row count when nav2 is absent")

    axis = [round(start + step * index, 6) for index in range(points)]
    axis_body = (
        _xml_element("0x7C696E75", unit, fmt="7")
        + _xml_element("0x7D6CD4DB", _xml_row(axis), fmt="7")
    )
    axis_children = (
        _xml_element("0x0", _xml_element("0x6D707974", "Raman Shift", fmt="7"))
        + _xml_element("0x1", axis_body)
    )
    if nav1:
        nav1_body = (
            _xml_element("0x6D707974", "X", fmt="7")
            + _xml_element("0x7C696E75", "um", fmt="7")
            + _xml_element("0x7D6CD4DB", _xml_row(list(nav1)), fmt="7")
        )
        axis_children += _xml_element("0x2", nav1_body)
    if nav2:
        nav2_body = (
            _xml_element("0x6D707974", "Y", fmt="7")
            + _xml_element("0x7C696E75", "um", fmt="7")
            + _xml_element("0x7D6CD4DB", _xml_row(list(nav2)), fmt="7")
        )
        axis_children += _xml_element("0x3", nav2_body)
    axis_root = _xml_element("0x7B697861", axis_children)

    setup_entries = (
        _xml_element("0x0", _xml_element("0x6D6D616E", "Laser (nm)", fmt="7")
                     + _xml_element("0x7D6C61DB", "532.0", fmt="7")
                     + _xml_element("0x8736F70", "532.04", fmt="5"))
        + _xml_element("0x0", _xml_element("0x6D6D616E", "Acq. time (s)", fmt="7")
                       + _xml_element("0x7D6C61DB", "1.0", fmt="7"))
    )
    date_entry = _xml_element(
        "0x0",
        _xml_element("0x6D6D616E", "date", fmt="7")
        + _xml_element("0x7D6C61DB", "2026/12/19", fmt="7"),
    )
    sample_entry = _xml_element(
        "0x0",
        _xml_element("0x6D6D616E", "Sample", fmt="7")
        + _xml_element("0x7D6C61DB", "synthetic", fmt="7"),
    )
    metadata_root = _xml_element(
        "0x6C62D4D9",
        _xml_element("0x7CECDBD7", date_entry)
        + _xml_element("0x8716361", setup_entries)
        + _xml_element("0x7C73E2D2", sample_entry),
    )
    tree = (
        _xml_element("0x6C7469D9", "synthetic export", fmt="7")
        + _xml_element("0x6D707974", "Raman", fmt="7")
        + _xml_element("0x7A74D9D6", axis_root)
        + metadata_root
    )

    matrix_rows = "\n".join(
        f'<LSX_Row Size="{points}">{_xml_row(_intensity(points, index))}</LSX_Row>'
        for index in range(rows)
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<LSX_Document>\n"
        f"<LSX_Tree>{tree}</LSX_Tree>\n"
        f"<LSX_Matrix>{matrix_rows}</LSX_Matrix>\n"
        "</LSX_Document>\n"
    )


def generate_horiba_labspec(path: Path | str) -> None:
    """Write a deterministic LabSpec text fixture."""
    Path(path).write_text(build_labspec(), encoding="utf-8", newline="\n")
