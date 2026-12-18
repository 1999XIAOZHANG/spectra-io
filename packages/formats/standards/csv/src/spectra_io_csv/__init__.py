"""CSV/TSV table plugin for spectra-io."""

from __future__ import annotations

from spectra_io import FormatPlugin

from .constants import EXTENSIONS
from .reader import parse_table, read_table
from .writer import render_table, write_table

plugin = FormatPlugin(
    name="csv",
    vendor="open standard",
    extensions=EXTENSIONS,
    magic=(),
    reader=read_table,
    writer=write_table,
    description="delimited text tables (.csv, .tsv)",
)

__all__ = ["parse_table", "plugin", "read_table", "render_table", "write_table"]
