"""Read the Shimadzu UVProbe ASCII export.

The export is an axis-first table under a "Spectrum Data" title row: a wavelength
column and one column per sample.
"""

from __future__ import annotations

from pathlib import Path

from spectra_io import Axis, Dataset, Metadata, Provenance
from spectra_io.table import parse_axis_first_table

#: The title row that marks a UVProbe export.
TITLE = "Spectrum Data"

#: The axis unit of a UVProbe export.
X_UNIT = "nm"

#: File extensions this reader claims.
EXTENSIONS = (".txt",)


def read_uvprobe(path: Path | str) -> Dataset:
    """Read a UVProbe export into a Dataset."""
    path = Path(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    return parse_uvprobe(text, source_path=str(path))


def parse_uvprobe(text: str, *, source_path: str | None = None) -> Dataset:
    """Parse the text of a UVProbe export."""
    table = parse_axis_first_table(text, format_name="shimadzu-uvprobe")

    metadata = Metadata()
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.lower().startswith(TITLE.lower()):
            metadata["shimadzu.title"] = stripped
            break

    x = table.axis
    y = table.values
    if y.shape[1] == 1:
        y = y[:, 0]

    unit = table.axis_unit or X_UNIT
    metadata["shimadzu.columns"] = table.header[1:]
    metadata["x.unit"] = unit

    if x.size > 1 and x[0] > x[-1]:
        x = x[::-1].copy()
        y = y[..., ::-1].copy()
        metadata["x.reversed"] = True

    provenance = Provenance(
        format_name="shimadzu-uvprobe",
        producer="Shimadzu UVProbe",
        source_path=source_path,
        notes=("UVProbe ASCII export",),
    )

    return Dataset(
        x=Axis(x, unit=unit, label=table.axis_label),
        y=y,
        metadata=metadata,
        provenance=provenance,
    )


def detect(head: bytes, suffix: str = "") -> bool:
    """True when the head looks like a UVProbe export.

    The title is an ordinary English phrase ("Spectrum Data") that also occurs
    in unrelated documents, for example the ``spectrum data cube`` key of an
    Allotrope ASM JSON export. The extension this plugin declares is therefore
    part of the evidence: without it the detector would claim any text file
    that happens to mention the phrase.
    """
    if suffix and suffix.lower() not in EXTENSIONS:
        return False
    text = head.decode("utf-8", errors="replace")
    return TITLE.lower() in text.lower()
