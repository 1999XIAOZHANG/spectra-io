"""Write JCAMP-DX files from the canonical Dataset."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from spectra_io import Dataset

from .constants import JCAMPDX_VERSION, KEY_DATATYPE, KEY_TITLE, KEY_XUNITS, KEY_YUNITS


def write_jcamp_dx(path: Path | str, dataset: Dataset) -> None:
    """Write a dataset as a .jdx file."""
    Path(path).write_text(render_jcamp_dx(dataset), encoding="utf-8", newline="\n")


def render_jcamp_dx(dataset: Dataset) -> str:
    """Render a dataset as JCAMP-DX text."""
    lines: list[str] = []

    title = dataset.metadata.get("title") or "spectra-io export"
    lines.append(f"##{KEY_TITLE}={title}")
    lines.append(f"##{KEY_DATATYPE}={_datatype(dataset)}")
    lines.append(f"##JCAMPDX={JCAMPDX_VERSION}")

    x_unit = dataset.x.unit or dataset.metadata.get("x.unit")
    y_unit = dataset.metadata.get("y.unit")
    if x_unit:
        lines.append(f"##{KEY_XUNITS}={x_unit}")
    if y_unit:
        lines.append(f"##{KEY_YUNITS}={y_unit}")

    x = np.asarray(dataset.x.values, dtype=np.float64)
    series = (
        [dataset.y] if dataset.y.ndim == 1 else [dataset.y[:, i] for i in range(dataset.y.shape[1])]
    )

    start = 1
    for values in series:
        end = start + len(values) - 1
        lines.append("##XYDATA=XY")
        lines.append(f"##XYPOINTS=({start}-{end})")
        for xi, yi in zip(x, values, strict=False):
            lines.append(f"{_num(xi)} {_num(yi)}")
        start = end + 1

    lines.append("##END")
    return "\n".join(lines) + "\n"


def _datatype(dataset: Dataset) -> str:
    """Pick a JCAMP-DX ``DATATYPE`` from metadata, falling back to axis units."""
    explicit = dataset.metadata.get("datatype") or dataset.metadata.get("jdx.datatype")
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip().upper()

    x_unit = _unit(dataset.x.unit or dataset.metadata.get("x.unit"))
    y_unit = _unit(dataset.metadata.get("y.unit"))
    title = str(dataset.metadata.get("title") or "").lower()
    if x_unit == "ppm" or "nmr" in title:
        return "NMR SPECTRUM"
    if x_unit == "m/z":
        return "MASS SPECTRUM"
    if "raman" in title or y_unit == "raman intensity":
        return "RAMAN SPECTRUM"
    if x_unit in {"cm-1", "cm⁻¹", "um"}:
        return "INFRARED SPECTRUM"
    if x_unit == "nm":
        return "UV/VIS SPECTRUM"
    return "INFRARED SPECTRUM"


def _unit(value: object) -> str:
    """Normalise a unit string for comparison."""
    return value.strip().lower() if isinstance(value, str) else ""


def _num(value: float) -> str:
    """Format a float so that it round-trips exactly."""
    return repr(float(value))
