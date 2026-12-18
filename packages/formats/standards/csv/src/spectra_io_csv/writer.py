"""Write the canonical Dataset as a delimited text table."""

from __future__ import annotations

from pathlib import Path

from spectra_io import Dataset

from .constants import DELIMITERS


def write_table(path: Path | str, dataset: Dataset) -> None:
    """Write a dataset as a CSV file."""
    Path(path).write_text(render_table(dataset), encoding="utf-8", newline="\n")


def render_table(dataset: Dataset, delimiter: str = ",") -> str:
    """Render a dataset as delimited text."""
    if delimiter not in DELIMITERS:
        delimiter = ","
    x = dataset.x.values
    values = dataset.to_2d()
    header = ["x"] + [f"y{index}" for index in range(dataset.n_series)]
    lines = [delimiter.join(header)]
    for row in range(dataset.n_points):
        cells = [repr(float(x[row]))]
        for value in values[row]:
            cells.append(repr(float(value)))
        lines.append(delimiter.join(cells))
    return "\n".join(lines) + "\n"
